# Functionality B handover inputs

Each file contains the four variables that A passes into `BRFN_FunctionalityB`. The handover uses `incidentId`, `incidentRevision`, `handoverMode` and `handover`. A and B use the same incident ID and the latest saved revision when a case returns. The [handover notes](../../../../../docs/operational-traceability.md#handover) describe the return values.

| Example | Starting case |
| --- | --- |
| [Confirmed](confirmed.json) | Confirmed finding, suspended listing and three relevant orders. |
| [Review only](review-only.json) | Earlier notification results are already saved. |
| [No matches](no-matches.json) | The completed order lookup found zero matches. |
| [Lookup failed](lookup-failed.json) | The order lookup failed and still needs attention. |
| [Lookup not run](lookup-not-run.json) | The incident reached B before an order lookup. |
| [Undetermined](undetermined.json) | Possible customer impact while investigation is still open. |

The linked [profiles](../demo-data/README.md) create the corresponding standalone starting states. For a joint run, the intake in A creates the incident and passes its own saved values to B.
