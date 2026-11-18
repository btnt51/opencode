# Queued media submit, resume, result and cancellation

| Route | Selected model | Submit snapshot | Cancel request |
| --- | --- | --- | --- |
| AssemblyAI Transcription | universal-2 | queued | none |
| Black Forest Labs Images | flux-pro-1.1 | queued | none |
| Fal Images | fal-ai/flux/schnell | queued | PUT to token cancel URL |
| Fal Video | fal-ai/veo3 | queued | PUT to token cancel URL |
| Google Video | veo-3.1-generate-preview | running | none |
| Replicate Images | black-forest-labs/flux-schnell | queued | POST to token cancel URL |
| Runway Video | gen4.5 | queued | DELETE on task URL |
| Stability Upscale | creative | queued | none |
| xAI Video | grok-imagine-video | running | none |

The [contract cards](evidence/rust-m0r4-queued-media/contracts.json) preserve source-derived inputs, initial snapshots, token shapes, status and result requests, decoder projections and terminal errors. Resume decodes the serialized token and immediately asks for the current status. Refresh returns a new snapshot. Result fetches the result without polling. When there is no cancel request, the public cancellation operation succeeds without dispatching HTTP.

The Black Forest Labs result contract eagerly fetches a signed image. The Google, Replicate and Runway rules constrain the lifetime of returned media URLs. The selected synthetic inputs document these branches.

MQ-FAL-RESUME-1 observes the shared queued mechanism through Fal Images. One isolated process writes the token and exits. A second process reads the same token bytes, resumes, refreshes, obtains a URL asset and sends the explicit cancel request. The asset is not fetched. The observation covers this local HTTP dispatch. A provider job outcome and the other eight route-specific physical lifecycles remain unobserved.
