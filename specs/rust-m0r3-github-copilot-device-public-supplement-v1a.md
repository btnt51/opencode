# Public supplement v1a — G01/G08 clarification

Only lowercase http:// or https:// prefix is removed; matching is case-sensitive,
then one trailing slash is removed. Do not infer general URL validation.

G08 removes all trailing slashes before checking the result:
"https://owned.example///" → "https://owned.example" → included;
"/" → "" → omitted. EnterpriseUrl metadata remains independently applicable.

Nine-fact contract, source/composition classification and zero-new-Original decision
are unchanged. Use exact supplied paths and stop at the first failed verification.
