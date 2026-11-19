# Form creation and recipient state

The Form API assigns the recipient through the owning session and its location. In the pinned native run, two sessions in one location created pending forms. One had a supplied ID and one had a generated ID. Each owner’s details and pending list returned its own form. Requests for the first form through either of the other sessions returned 404.

The location-wide list returned both forms in the shared location and none in the second location. The volatile event stream emitted two `form.created` events whose form information matched the creation responses exactly. The tested forms used a single required string field. The source contract enumerates six field variants.

The observer closed before server stdin EOF. Process exit, reap, listener refusal and temporary-root cleanup passed. Answer, rejection and cancellation are separately qualified.
