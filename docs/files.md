# Files and thumbnails

Uploads take an entity or a type and ID, followed by a local file path.
For example, `(sg:upload! sg 'Version 7 "clip.mov")` uploads to Version 7.
All three upload procedures return a site-aware
`Attachment` reference you can use immediately. The library makes no
follow-up query. These examples define procedures so loading them does
not transfer files.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (upload-review! sg version path)
  (sg:upload! sg version path
    '((field_name . sg_uploaded_movie)
      (display_name . "Animation Review")
      (tag_list . ("animation" "review")))))

(define (download-review! sg version-id destination)
  (define version
    (sg:find-one sg
      (sg:query 'Version
        (sg:where (= id version-id))
        (sg:select 'sg_uploaded_movie))))
  (sg:download! sg (version 'sg_uploaded_movie) destination))
```

The upload options association list is optional. Omit it to attach a
file without setting a specific field. Keys may be symbols or strings.

| Option | Value |
| --- | --- |
| `field_name` | File/Link field name as a symbol or string |
| `display_name` | Label for the uploaded file |
| `tag_list` | List of nonempty strings without commas, joined for the SDK |
| `created_at` | Python datetime passed to the SDK |

For `attachment-url`, `download` and `download!`, pass an Attachment ID
or an Attachment from an upload, an entity query or a populated file
field. File links containing a URL also work. The SDK uses the supplied
URL when available and otherwise constructs one from the Attachment ID.

| Call | Result |
| --- | --- |
| `(sg:attachment-url sg movie)` | Download URL |
| `(sg:download sg movie)` | Scheme bytevector containing the whole file |
| `(sg:download! sg movie destination)` | Destination path after streaming to disk |

Use `download!` for large files. The SDK opens the destination for writing
before the transfer begins. An existing file can be overwritten even if
the download fails. Use a fresh path when preserving the old file matters.

## Thumbnails

```scheme
(import (scheme base) (only (ocotillo python) None)
        (prefix (ocotillo shotgun) sg:))

(define (set-previews! sg version poster-path strip-path)
  (sg:upload-thumbnail! sg version poster-path)
  (sg:upload-filmstrip! sg version strip-path))

(define (reuse-poster! sg version shot asset)
  (sg:share-thumbnail! sg (list shot asset) version))

(define (share-strip! sg shot asset strip-path)
  (sg:share-thumbnail! sg (list shot asset) strip-path
    '((filmstrip_thumbnail . #t))))

(define (clear-previews! sg version)
  (sg:update! sg version `((image . ,None))))
```

`share-thumbnail!` takes a nonempty list of target entities followed by a
source entity, a type and ID, or a local path. For example,
`(sg:share-thumbnail! sg targets 'Version 7)` shares Version 7's preview.
A path uploads the image once. A source entity
reuses its existing preview. The original target list stays intact.
Sharing returns an Attachment reference, or `#f` if the SDK reports a
cleared thumbnail. Local thumbnail uploads accept the upload metadata
options above except `field_name`, which the SDK selects.

Filmstrip frames must be 240 pixels wide and arranged horizontally. A
regular thumbnail must be present for the filmstrip to appear. Clearing
the regular image also clears the filmstrip. See the
[SDK thumbnail reference](https://developers.shotgridsoftware.com/python-api/reference.html#shotgun_api3.shotgun.Shotgun.upload_filmstrip_thumbnail).
All file operations are synchronous and propagate SDK failures. The library
adds no retries.
