"""Profile photos: anyone with a login may add one; nobody has to.

The upload is decoded and drawn again as a square WebP (512 px, plus a 128 px
thumbnail for lists), so nothing of the original file survives: no EXIF, no GPS
position from the phone camera, no hidden payload. Phone photos are turned the way
the camera held them (EXIF orientation) before the centre is cropped.

Limits: 8 MB upload, 40 megapixels (checked from the header before decoding, so a
small file that expands to a huge image is refused), JPEG, PNG or WebP only.
"""

import io

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import models
from app.models import new_id
from app.services import audit

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000
FORMATS = {"JPEG", "PNG", "WEBP"}
SIZE, THUMB = 512, 128
BACKGROUND = (14, 16, 19)  # transparent parts of a PNG sit on the app's dark card colour


def _unreadable() -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="That file isn't a photo GymFlow can read. Use a JPG, PNG or WebP photo.")


def _webp(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, format="WEBP", quality=84, method=4)  # no exif= or icc_profile=: nothing is carried over
    return out.getvalue()


def process(raw: bytes) -> tuple[bytes, bytes]:
    """The stored photo and thumbnail for an uploaded file, or a 413/422 explaining why not."""
    if not raw:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a photo first.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="That photo is over 8 MB. Pick a smaller one.")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format not in FORMATS:
                raise _unreadable()
            if img.width * img.height > MAX_PIXELS:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="That photo has too many pixels. Pick a smaller one.")
            img.load()
            upright = ImageOps.exif_transpose(img)
            if upright.mode in ("RGBA", "LA", "P", "PA"):
                rgba = upright.convert("RGBA")
                flat = Image.new("RGB", rgba.size, BACKGROUND)
                flat.paste(rgba, mask=rgba.getchannel("A"))
                upright = flat
            square = ImageOps.fit(upright.convert("RGB"), (SIZE, SIZE), Image.Resampling.LANCZOS)
            thumb = square.resize((THUMB, THUMB), Image.Resampling.LANCZOS)
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise _unreadable() from exc
    return _webp(square), _webp(thumb)


def set_photo(db: Session, user: models.User, raw: bytes) -> models.ProfilePhoto:
    image, thumb = process(raw)
    db.execute(delete(models.ProfilePhoto).where(models.ProfilePhoto.user_id == user.id))
    db.flush()
    photo = models.ProfilePhoto(id=new_id(), user_id=user.id, image=image, thumb=thumb)
    db.add(photo)
    user.photo_id = photo.id
    audit.record(db, user.gym_id, user, "account.photo_set", "user", user.id, None)
    db.commit()
    return photo


def remove_photo(db: Session, user: models.User, actor: models.User | None = None, commit: bool = True) -> None:
    db.execute(delete(models.ProfilePhoto).where(models.ProfilePhoto.user_id == user.id))
    if user.photo_id is not None:
        user.photo_id = None
        audit.record(db, user.gym_id, actor or user, "account.photo_remove", "user", user.id, None)
    if commit:
        db.commit()


def photo_bytes(db: Session, user: models.User | None, size: str) -> bytes:
    """The image for <img>: 404 when the person has no photo."""
    photo = db.get(models.ProfilePhoto, user.photo_id) if user and user.photo_id else None
    if photo is None or photo.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No photo")
    return photo.thumb if size == "thumb" else photo.image
