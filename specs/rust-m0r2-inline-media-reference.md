# Inline media body, result and error witnesses

| Route | Selected model | Request body | Success projection |
| --- | --- | --- | --- |
| Deepgram transcription | nova-3 | JSON audio URL | Transcript, word timings, language and duration |
| Google images | gemini-3.1-flash-image | JSON prompt and image modality | Provider-declared PNG and three decoded bytes |
| Meta images | muse-image-1.0 | JSON model and prompt at the explicit endpoint | WebP URL and format |
| Stability images | core | Multipart prompt | Three decoded bytes with octet-stream type |
| xAI images | grok-imagine-image | JSON model and prompt | Provider-declared JPEG URL |
| Z.ai images | glm-image | JSON model and prompt | URL with octet-stream fallback |

Each route has one successful response and one schema-valid response with no result. The latter projects InvalidProviderOutput with the route-specific message and compact original response body. The public data files record all six request bodies and all twelve responses.

These cases are constructed from source. Three synthetic bytes establish the decoder projection and declared type. The URL cases preserve URL assets without fetching them. The witnesses cover inline behavior. Provider execution, file contents, queued and streamed behavior, cancellation and physical cleanup remain outside this qualification.
