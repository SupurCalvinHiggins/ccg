.atlasti is an archive
the project structure is stored in project.aprx
The top-level tag is <storedHU>.
The top-level tag contains a <media> tag.
The <media> tag contains 0 or more <medium> tags
The <medium> tags have `content="<str>"` and `name="<str>"` attributes
`content` is used to locate data on disk
`name` is the user visible filename
has `guid`
the top level tag also contains a <documents> tag
the <documents> tag contains 0 or more <document> tags
each <document> tag has a `name` attribute and `medium` (associated medium GUID)
each document tag contains zero or more <layer> tags
each <layer> tag contains zero or more <quotation> tags
each <quotation> tag has a `guid` attribute
`guid` is used to link quotations to codes
each <quotation> contains **one** (assumption: verify this, report parse error) <location> tag
each <location> tag contains **one** (assumption verify this) <segmentedTextLoc> tag
segmentedTextLoc has four attributes: sSegment, sOffset, eSegment, eOffset
these attributes allow segment text lookup
the top level tag contains a <tags> tag
<tags> contains 0 or more <tag> tags
each <tag> has a `name` and `guid` attribute
<tag> is a code, `name` is the textual version of the code
the top level tag contains a <links> tag
<links> contains 0 or more <tagQuotLink> tags
<tagQuotLink> has `target_guid` and `source_guid` attributes
`target_guid` is quote guid, `source_guid` is code guid
the content is stored in `contents` subfolder
each document is stored in a separate folder named after the associated content str
inside each folder is a `content` file
content files follow this format:
section 0 (header):
16 bytes (ID)
u64[12] A[i] is the section i offset (section i is from A[i] to A[i+1], A[11] is filesize)
section 1 (text):
UTF-16LE, no BOM, paragraphs end in U+2029
section 2 (segment map):
u32 text length
u32 0
u32 segment count n
struct[n] n segment records
    - u32 segment id       
    - u32 start    position in text
    - 8 bytes of ignore
[potentially more sections]
