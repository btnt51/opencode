# Public acceptance brief v1.0 — 1-156 / M0.46.r06

- **ME01**. Verify the accepted archived Original M0F runner v1.3 full-r1 artifact and successful lifecycle cleanup.
- **ME02**. The origin request uses “M0F origin discovered instruction”. The initial instruction event has seq3 and no chronological text.
- **ME03**. Move and wait succeed for the same session. The control delivery and move events appear at seq15 and seq16. A destination prompt reaches the provider.
- **ME04**. That request uses the original baseline and a chronological developer update explaining that the origin AGENTS.md no longer applies, with “M0F destination discovered instruction”. Verify this text against update event seq20 and SHA 217ace6006e6cc309efdc3b320fbd696ea9537e3d5d044bd2b23a654726dc453.
- **ME05**. Roles in the next request are user, assistant, user, developer, user. The move notice precedes the developer update and the destination prompt follows it. Reopening retains the destination, the same baseline and update at index3, and provider route. Replayed readings of the update have the same event identity and text.
- **ME06**. Audit operation IDs, source hashes, archived cleanup, canonical check and independent review. The evidence concerns preservation of baseline and exact chronological text in the observed Move. Other epoch transitions and broad restart guarantees need their own evidence.
