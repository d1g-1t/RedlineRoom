# DOCX export (OOXML)

## Status

**[не проверено]** — official ECMA-376 Part 1 text was not successfully retrieved at implementation time (D6). Element names follow the X1 list in TZ § 5.

## Implemented X1 elements (only in `src/redline_room/export/ooxml.py`)

| Element | Use |
|---|---|
| `w:ins` | Inserted suggestion / redline |
| `w:del` / `w:delText` | Deleted suggestion / redline |
| `w:id`, `w:author`, `w:date` | Revision attributes |
| `w:commentRangeStart`, `w:commentRangeEnd`, `w:commentReference` | Comment anchors |
| `comments.xml` | Comment bodies |

README does **not** claim full Microsoft Word compatibility.
