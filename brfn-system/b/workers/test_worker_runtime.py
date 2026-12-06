"""Exercise the Camunda job boundary independently of storage and the network."""

import unittest
from unittest.mock import Mock, patch

from reviewer_evidence import CompletionEvidencePending
from run_b_workers import CamundaError, process_job


class WorkerRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.handler = Mock(return_value={"bSend": {"route": "review"}})
        self.job = {
            "type": "brfn-b-send-and-record", "jobKey": "12",
            "processInstanceKey": "22", "elementInstanceKey": "23",
            "retries": 3, "variables": {"bMessageDraft": {"messageSummary": "Affected batch"}},
        }
        self.handlers = {self.job["type"]: self.handler}
        self.expected_case = patch("run_b_workers.parse_handover_input", return_value={
            "incidentId": "I1", "incidentRevision": 4,
        })
        self.expected_case.start()
        self.addCleanup(self.expected_case.stop)

    @patch("run_b_workers.read_operator_completion")
    def test_delayed_completion_evidence_retries_without_sending(self, read_evidence):
        read_evidence.side_effect = CompletionEvidencePending("Audit record pending")
        process_job(self.client, self.handlers, self.job)
        self.handler.assert_not_called()
        self.client.request.assert_called_once_with("POST", "/jobs/12/failure", {
            "retries": 2, "retryBackOff": 1000, "errorMessage": "Audit record pending",
        })

    @patch("run_b_workers.read_operator_completion")
    def test_exhausted_evidence_retry_routes_to_recovery_without_sending(self, read_evidence):
        read_evidence.side_effect = CompletionEvidencePending("Audit record pending")
        process_job(self.client, self.handlers, self.job | {"retries": 1})
        self.handler.assert_not_called()
        method, path, body = self.client.request.call_args.args
        self.assertEqual(("POST", "/jobs/12/completion"), (method, path))
        self.assertEqual(body["variables"]["bSend"]["route"], "recover")

    @patch("run_b_workers.read_operator_completion")
    def test_transient_gateway_error_reports_failure_with_backoff(self, read_evidence):
        read_evidence.side_effect = CamundaError(503, "Unavailable")
        process_job(self.client, self.handlers, self.job)
        self.handler.assert_not_called()
        self.client.request.assert_called_once_with("POST", "/jobs/12/failure", {
            "retries": 2, "retryBackOff": 2000, "errorMessage": str(read_evidence.side_effect),
        })

    @patch("run_b_workers.read_operator_completion")
    def test_gateway_outage_reraises_when_failure_report_also_fails(self, read_evidence):
        read_evidence.side_effect = CamundaError(503, "Unavailable")
        self.client.request.side_effect = CamundaError(503, "Gateway unreachable")
        with self.assertRaises(CamundaError):
            process_job(self.client, self.handlers, self.job)
        self.handler.assert_not_called()

    @patch("run_b_workers.read_operator_completion")
    def test_reactivated_job_with_saved_form_uses_native_completion(self, read_evidence):
        evidence = {"actorId": "demo", "userTaskKey": "14"}
        read_evidence.return_value = evidence
        process_job(self.client, self.handlers, self.job)
        self.handler.assert_called_once_with(self.job["variables"], evidence)
        self.client.request.assert_called_once_with("POST", "/jobs/12/completion", {
            "variables": {"bSend": {"route": "review"}},
        })


if __name__ == "__main__":
    unittest.main()
