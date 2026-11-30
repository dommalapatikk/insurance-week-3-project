# Week 2 source data policy

Do not commit downloaded source documents until their reuse terms have been
reviewed. Store approved raw files locally under `raw/` (ignored by Git), keep
them immutable, and record a source-manifest entry with:

- document title, publisher, and canonical URL;
- original language and document type;
- publication/effective date where available and retrieval date;
- SHA-256 checksum;
- reuse/redistribution status and terms reference;
- applicable premium year or validity period.

The public repository should contain the manifest schema and source links, not
copies of documents with unverified reuse rights. No corpus completeness claim
is permitted; report exactly which sources were included.
