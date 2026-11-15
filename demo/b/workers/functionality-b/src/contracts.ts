// The supplied Part 1 job names are the current working contract.
// No business handler is registered or completed by the setup probe.
export const B_PROCESS_ID = "BRFN_FunctionalityB";
export const B_JOBS = {
  LoadIncident: "brfn-b-load-incident",
  AssessCommunication: "brfn-b-assess-communication",
  RecordNoRecipients: "brfn-b-record-no-recipients",
  SendAndRecord: "brfn-b-send-and-record",
  RecordFollowUp: "brfn-b-record-follow-up",
  AssembleReview: "brfn-b-assemble-review",
  ValidateAndSaveReview: "brfn-b-save-review",
} as const;
