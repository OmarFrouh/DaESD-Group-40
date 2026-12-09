# Fictional catalogue and profiles

[`catalog.json`](catalog.json) is the catalogue for dataset `brfn-demo-v1`. `PROD-01` belongs to `SUP-01`. `CUS-01` has two affected orders (`ORD-01` and `ORD-02`), and `CUS-02` has one (`ORD-03`). B groups the orders by customer and keeps the links to each order.

[`scenario-profiles.json`](scenario-profiles.json) defines separate starting states for standalone B checks. The zero-recipient profile uses a completed lookup with no relevant purchases. The failed-lookup profile records an error. The review-only profile seeds provider acceptance so B can load and show earlier results.

The [demo launcher](../../../README.md#start-the-system-macos-windows-linux) creates the shared database for A and B. Standalone checks can use a named profile instead. The [database notes](../../../database/README.md) explain initialisation and case revisions.
