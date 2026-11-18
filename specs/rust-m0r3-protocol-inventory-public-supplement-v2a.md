# Auxiliary scope and ordering v2a

PI01–06 unchanged. AuxiliaryDisposition `{id:string,scope_ids:string[],disposition:"aggregate"|"framing"|"transport"|"shared-helper"|"continuation-helper"|"media-helper"|"other",reason:string,owner:string,source_refs:string[]}`. IDs unique with prefix aux:. Reason nonempty and owner explicit existing owner; other requires a specific reason, never unresolved placeholder.

Oracle adds required_scope_ids:Array<string>: exactly67 ai-key:<accepted-key> IDs for keys equal to ./protocols or beginning ./protocols/. This does not include all197 package keys/257 source roots. Protocol/alias/variant/media records may include scope_ids (default[]). Their union with auxiliary scope_ids equals required67; unknown scope IDs fail. A scope may relate to multiple records. Four provider-local protocols and bridge remain required even outside this67-key subset. Primary counts20/43/23/2/3 unchanged.

Coordinator supplies approved-scope-ids1.json `{schema_version:1,origin:Ref,required_scope_ids:string[]}` and approved-provider-media-ids1.json `{schema_version:1,origin:Ref,provider_ids:string[],media_ids:string[]}` under /home/btnt51/ai/opencode/specs/evidence/rust-m0r3-protocol-inventory/. First has67IDs, second43/23. Provenance refs never grant raw-inventory decode permission.

Ordering: publication/oracle collection arrays unordered unless an earlier explicit contract states otherwise. Join IDs/cell keys/exposure(import,entry) pairs. Treat facts, conditions, reference-ID lists and question blocks as unique unordered collections. No position-sensitive deep comparison. Express meaningful procedural order within a statement's content. No capability/runtime/scope expansion;220cells unchanged.
