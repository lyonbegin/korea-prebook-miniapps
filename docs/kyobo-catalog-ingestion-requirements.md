# Kyobo catalog ingestion requirements (2026-11-29)
## Discovery gate
First validate the entire public menu/category hierarchy and map each route to its permitted data source. Record observed sort options, request parameters, response schemas, pagination and coverage. Do not claim coverage from candidate counts alone.
## Ordering
- Collect each category in Kyobo's observed sales/popularity order, not publication date.
- Preserve category membership, original rank, sort label, timestamp and source provenance.
- Process high-ranked titles across categories first; use rank bands 1–20, 21–100, then lower ranks as a proposed configurable default. No fixed final catalog cutoff.
- Deduplicate by stable product identifier/ISBN while preserving all category ranks.
- Only use approved catalog APIs or authorized feeds, honor request limits and access restrictions. Do not guess sort parameter values.
## Matching
Search an authorized Scribd metadata source or existing lawfully obtained index by title, then author/ISBN/edition as available. Record document ID and candidate evidence. Distinguish exact match, uncertain, no result and request error; an error is not a negative match. Exclude partial/incorrect editions from automatic listing. Preserve uploader vs author and upload date vs publication date separately.
## Data contract
Keep catalog records, category memberships and rankings, match evidence, and content rights status distinct. Only expose records meeting match and publication/use rights requirements. Do not copy protected covers/descriptions/content without permission. No acquisition of protected files in this stage.
## Completion
Produce deduplicated category hierarchy, menu-route-source map, popularity sort verification, pagination proof, and a reproducible authorized metadata ingestion test before bulk operation. UI work is separate.
