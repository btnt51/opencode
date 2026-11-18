# Streaming media framing, decoder, EOF and cancellation

| Route | Selected model | Framing | Normal completion |
| --- | --- | --- | --- |
| Cartesia Speech | sonic-3 | SSE | EOF after a done record |
| Deepgram Speech | aura-2-thalia-en | Raw audio bytes | EOF with audio |
| ElevenLabs Speech | eleven_flash_v2_5 | Newline-delimited JSON | EOF with audio and optional timestamps |
| Google Speech | gemini-3.1-flash-tts-preview | SSE | EOF with audio |
| Google Transcription | gemini-3.5-transcribe | SSE | EOF after a recorded finish reason |
| OpenAI Images | gpt-image-1.5 | SSE | EOF after a completed image |
| OpenAI Speech | gpt-4o-mini-tts | SSE | EOF after a speech done record |
| OpenAI Transcription | gpt-4o-mini-transcribe | SSE | EOF after a done transcript |

The [contract cards](evidence/rust-m0r3-streaming-media/contracts.json) specify the selected stream requests, response frames, decoder projections and error cases. The response bytes are synthetic. Normal end runs the decoder's finish step after upstream exhaustion. A done record is a semantic condition, and the stream must still end for normal finish.

All eight routes use the shared media stream mechanism. An early consumer exit stops upstream consumption and skips normal finish. These streaming route interfaces have no protocol-level cancel operation.

MS07.CANCEL tests physical cancellation for OpenAI Speech at the shared HTTP stream boundary. Its receiver holds the real loopback SSE response open after the first audio delta. The other seven cards document source-derived applicability of that mechanism. Their route-specific physical effects, provider generation and media file validity are outside this qualification.
