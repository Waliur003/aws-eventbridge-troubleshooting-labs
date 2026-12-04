import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    detail = event.get("detail", {})

    finding_id = detail.get("finding_id", "UNKNOWN")
    severity = detail.get("severity", "UNKNOWN")
    phase = detail.get("phase", "UNKNOWN")

    logger.info(
        "Processed security finding: %s",
        json.dumps({
            "finding_id": finding_id,
            "severity": severity,
            "phase": phase,
            "event_id": event.get("id"),
            "event_source": event.get("source"),
            "request_id": context.aws_request_id
        })
    )

    return {
        "statusCode": 200,
        "finding_id": finding_id,
        "status": "PROCESSED"
    }