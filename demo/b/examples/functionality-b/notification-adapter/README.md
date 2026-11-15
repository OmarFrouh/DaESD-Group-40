# Notification simulator examples

[`examples.json`](examples.json) shows requests and outcomes for fictional customers. It includes acceptance for `CUS-01`, a failed attempt for `CUS-02`, and wording for a concern that has yet to be confirmed. Each technical error is a separate example.

B saves an operation ID and its result so retries can reuse the same record. Simulator acceptance records that the send was accepted. Evidence of customer contact is stored separately. The [worker notes](../../../workers/functionality-b/README.md) describe the policies used for the demo.
