# LostLens — Stage 4: AI Model Selection & Compatibility

**Date:** 2026-12-10  
**SDK:** `google-genai==1.75.0` (official current Python SDK)

---

## 1. Selected Models

| Capability | Selected Model | Modality | Output / Dimensions |
| :--- | :--- | :--- | :--- |
| **Vision Intelligence** | `gemini-3.5-flash-lite` | Image (JPEG, PNG, WebP) + Text | Structured JSON (`VisionAnalysisResult`) |
| **Description Intelligence** | `gemini-3.5-flash-lite` | Text | Structured JSON (`DescriptionAnalysisResult`) |
| **Text Embeddings** | `gemini-embedding-001` | Text | `768`-dim float vector (`output_dimensionality=768`) |
| **Image Embeddings** | *Not enabled in Stage 4* | — | Kept separate (`image_embedding` column reserved) |

*(Note: Updated from `gemini-2.5-flash` to `gemini-3.5-flash-lite` after live API check returned `404 NOT_FOUND` recommending `gemini-3.5-flash-lite` for new API keys.)*

## 2. Compatibility & Vector Space Findings

- **Text Embeddings:** `client.models.embed_content(model="gemini-embedding-001", contents=..., config=types.EmbedContentConfig(output_dimensionality=768))` produces 768-dimensional vectors, matching `ItemCharacteristics.text_embedding` (`Vector(768)`).
- **No Cross-Modal Assumption:** `gemini-embedding-001` is a text embedding model. We do **not** assume image and text embeddings share a comparable vector space; `image_embedding` remains a separate column and is not compared against `text_embedding`.

## 3. Limitations & Constraints

- Requires `GEMINI_API_KEY` configured server-side.
- Rate limits and quotas depend on the configured Gemini API tier; transient `429`/`503` errors are handled with controlled retries without overwriting existing valid embeddings.
- Official SDK reference: `google-genai` Python SDK (`python-sdk/README.md#google-gen-ai-sdk/models/embed-content`).
