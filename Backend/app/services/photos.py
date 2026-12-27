"""Profile photos: anyone may have one; nobody has to.

One photo per person. A member's photo sits on their member record, so the member
(on My account) and the front desk (on Members) see and change the same picture,
and members without a login can have one too. Staff keep theirs on their login,
including when they train here as a member.

The upload is decoded and drawn again as a square WebP (512 px, plus a 128 px
thumbnail for lists), so nothing of the original file survives: no EXIF, no GPS
position from the phone camera, no hidden payload. Phone photos are turned the way
the camera held them (EXIF orientation) before the centre is cropped.

Limits: 8 MB upload, 40 megapixels (checked from the header before decoding, so a
small file that expands to a huge image is refused), JPEG, PNG or WebP only.
"""

import io

from fastapi import HTTPException, Request, status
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


Holder = models.User | models.Member


def holder_for_login(user: models.User) -> Holder:
    """Where a login's photo lives: a member's on their member record, staff on the login."""
    if user.role.name == "member" and user.member is not None:
        return user.member
    return user


def holder_for_member(member: models.Member) -> Holder:
    """A member record shows the staff login's photo when gym staff train as it."""
    return member.user if member.staff_login else member


def _owner(holder: Holder) -> tuple:
    if isinstance(holder, models.Member):
        return models.ProfilePhoto.member_id, "member", holder.id
    return models.ProfilePhoto.user_id, "user", holder.id


async def read_upload(request: Request) -> bytes:
    """The photo is the request body (image/jpeg, image/png or image/webp), read with a
    cap so an oversized upload is cut off early instead of being held in full first."""
    too_big = HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="That photo is over 8 MB. Pick a smaller one.")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_UPLOAD_BYTES:
        raise too_big
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_UPLOAD_BYTES:
            raise too_big
    return bytes(body)


def set_photo(db: Session, holder: Holder, raw: bytes, actor: models.User) -> models.ProfilePhoto:
    image, thumb = process(raw)
    column, kind, holder_id = _owner(holder)
    db.execute(delete(models.ProfilePhoto).where(column == holder_id))
    db.flush()
    photo = models.ProfilePhoto(id=new_id(), image=image, thumb=thumb, **{f"{kind}_id": holder_id})
    db.add(photo)
    holder.own_photo_id = photo.id
    action = "member.photo_set" if kind == "member" else "account.photo_set"
    audit.record(db, holder.gym_id, actor, action, kind, holder_id, None)
    db.commit()
    return photo


def remove_photo(db: Session, holder: Holder, actor: models.User, commit: bool = True) -> None:
    column, kind, holder_id = _owner(holder)
    db.execute(delete(models.ProfilePhoto).where(column == holder_id))
    if holder.own_photo_id is not None:
        holder.own_photo_id = None
        action = "member.photo_remove" if kind == "member" else "account.photo_remove"
        audit.record(db, holder.gym_id, actor, action, kind, holder_id, None)
    if commit:
        db.commit()


def stored_photo(db: Session, holder: Holder | None) -> models.ProfilePhoto | None:
    if holder is None or holder.own_photo_id is None:
        return None
    photo = db.get(models.ProfilePhoto, holder.own_photo_id)
    _, kind, holder_id = _owner(holder)
    return photo if photo is not None and getattr(photo, f"{kind}_id") == holder_id else None


def photo_bytes(db: Session, holder: Holder | None, size: str) -> bytes:
    """The image for <img>: 404 when the person has no photo."""
    photo = stored_photo(db, holder)
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No photo")
    return photo.thumb if size == "thumb" else photo.image


def give_to_login(db: Session, member: models.Member, user: models.User) -> None:
    """Staff start training as a record that has a photo: it becomes the login's photo
    when the login has none (it's the same person), otherwise the login's is kept."""
    photo = stored_photo(db, member)
    member.own_photo_id = None
    if photo is None:
        return
    if user.own_photo_id is None:
        photo.member_id, photo.user_id = None, user.id
        user.own_photo_id = photo.id
    else:
        db.delete(photo)
    db.flush()
