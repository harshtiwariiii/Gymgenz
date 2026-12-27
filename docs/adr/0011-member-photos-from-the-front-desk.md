# ADR 0011: Member photos from the front desk

**Status:** accepted, 2026-12-13. Changes where photos are kept, from [ADR 0010](0010-my-account-photos-devices-train-here.md).

**Context.** ADR 0010 kept each photo on a login, so only people with a login could have one. At the desk, the people who most need a face next to a QR card are walk-in members without a login. A QR screenshot can be shared; a face can't.

**Decision.**
- **One photo per person, kept on the member record.** `profile_photos` gets `member_id`, and `members` gets `photo_id`. Each row belongs to exactly one login or one member record (check constraint `ck_profile_photos_one_owner`). A member's photo is kept on their member record, so the member (My account) and the front desk (Members) see and change the same picture. Staff keep theirs on their login, including when they train here as a member.
- **The front desk adds it.** Owners and receptionists use `PUT /members/{id}/photo` and `DELETE /members/{id}/photo`. The upload goes through the same pipeline as My account: 8 MB cap, 40-megapixel check, re-drawn WebP with no metadata. Trainers can see photos but not change them. Other gyms get 404. A staff login's own record and an erased record get 409. The member and record are checked before the upload is read. Changes are written to the audit log as `member.photo_set` and `member.photo_remove`. The page asks for the member's OK before taking a photo. On phones and tablets the page shows **Take photo** (an input with `capture`, the rear camera at the desk and the front one on My account) next to **Choose from gallery**, because Chrome on Android 14 and later can open a plain image picker on the gallery only.
- **Check-in and the attendance list show the face.** `POST /attendance/check-in` and `GET /attendance` return `member_photo_id`, so the desk sees the photo beside the membership status and on every visit in the list. The list loads the visits' member records in one query, with their logins, so staff who train here show their login photo.
- **Linking keeps one photo.** When staff start training as an existing record that has a photo, the photo moves to their login if the login has none. Otherwise the login's photo is kept and the record's photo is deleted. When they stop, the photo stays with the login.
- **Migration `f2a6d8c4b1e9`.** Photos that members added to their login move to their member record. Downgrading moves them back to the login, and deletes photos of records that have no login, because the old schema can't hold them.

**Consequences.**
- Members without a login can have a photo, and it is in their data export and deleted on erasure like the rest of their data.
- `User.photo_id` and `Member.photo_id` are now read-only properties that pick the right row. The columns are mapped as `own_photo_id`, so the API fields keep their names.
- A member can remove a photo the desk took, and the desk can replace one the member chose. Either change is logged.
