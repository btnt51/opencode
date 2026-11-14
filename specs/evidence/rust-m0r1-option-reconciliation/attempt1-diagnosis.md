# M0.30.r02 attempt1 — unsuccessful

First coordinator check stopped before public QA. It required every captured
`accepted_at_r05` value to be Boolean true. Older accepted authorities omit the
Boolean `accepted` and use `status: accepted`; their captured Boolean is null.
The32affected parameter references had matching IDs/hashes, accepted parameter
verdicts and accepted matrix cases. No Original behavior failed here.

Attempt2 retains exact null metadata and separately validates the accepted status,
current direct verdict/cell and source identities. Explicit Boolean false is not
accepted. Candidate/check1 remain preserved; no runtime replay was performed.
