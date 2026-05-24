# FinTransFlow

FinTransFlow is a dual-core agentic platform for bilingual annual report translation, focused on Chinese-English business documents, especially listed-company annual reports.

## Core A: Operations Core

This core automates the business workflow from quote request to final delivery:

- client intake
- quote generation
- approval and payment handling
- order creation
- project tracking
- preprocessing workflow
- delivery and archive

## Core B: Translation Intelligence Core

This core handles translation-specific intelligence:

- document parsing
- OCR routing
- section segmentation
- translation memory retrieval
- glossary enforcement
- AI translation
- AI revision
- QA checks
- quality estimation / routing
- human review queue
- final assembly

## Project focus

- Chinese ↔ English annual report translation
- Domain: annual reports / financial business documents
- Main example data: TSMC bilingual annual reports from 2019–2024
- Support file formats: PDF and DOCX first
- Use historical bilingual annual reports as translation memory and terminology source
- Train a lightweight quality estimation / routing model instead of fine-tuning a large translation model

## Constraints

- This is not a generic translation platform for all document types
- This is not a full CAT tool replacement
- Do not over-engineer for unsupported formats such as PPT, Excel, InDesign, or website localization
- Prioritize modularity, maintainability, and demo readiness

## Initial deliverables

1. Backend API with clear modular services
2. Frontend dashboard for quote/project/review flow
3. Data pipeline for parsing annual reports into sections and segments
4. TM + glossary-aware translation pipeline
5. QA and routing pipeline
6. Basic training pipeline for segment risk scoring
