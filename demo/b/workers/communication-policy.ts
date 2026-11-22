export const CONTACT_REQUIRED = 'separateEvidenceRequired' as const;
export const ACCEPTED_SENDING = 'acceptedSendingWithResolvedFollowUp' as const;
export type CommunicationCompletionRule = typeof CONTACT_REQUIRED | typeof ACCEPTED_SENDING;
