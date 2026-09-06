# Refine Content legacy UI parity

## Why

The Content frontend keeps the new product capabilities but its Offer creation, file extraction, and image studio surfaces have weaker hierarchy and alignment than the legacy OpenLucid frontend.

## What changes

- Rebuild Offer creation as a three-step modal without changing the existing atomic Offer + Knowledge command.
- Reuse one full-width file-extraction dropzone in Offer and Knowledge surfaces.
- Consolidate the image studio control rail into one vertically aligned card, rename the canvas heading, and simplify refinement input.

## Out of scope

- Backend, API, ORM, authentication, and Content/DAM capability changes.
- New upload or image-generation request paths.

