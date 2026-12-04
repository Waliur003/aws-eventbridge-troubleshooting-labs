# Amazon EventBridge — Production Troubleshooting Labs

**Hands-On AWS Cloud Engineering & Cloud Security Engineering**

## Overview

This repository contains 10 hands-on Amazon EventBridge troubleshooting labs designed to simulate real production incidents.

Amazon EventBridge is a serverless event-routing service used to connect AWS services, applications, and event-driven workloads.

Cloud Engineers and Cloud Security Engineers use EventBridge for infrastructure automation, security monitoring, application integration, scheduled operations, and event-driven architectures.

However, EventBridge integrations can fail because of incorrect event patterns, disabled rules, target permissions, IAM configuration, schedule failures, missing dead-letter queues, cross-account authorization, and EventBridge Pipes processing problems.

This repository demonstrates how to investigate, reproduce, remediate, and verify these failures using AWS CLI, Linux Bash, CloudWatch, and AWS security best practices.

Each lab follows a production incident response workflow rather than only demonstrating basic AWS configuration.

---

## 01. Repository Objectives

The main objectives are to:

- Understand EventBridge architecture and event routing.
- Troubleshoot EventBridge rules and event patterns.
- Investigate failed target invocations.
- Diagnose EventBridge Scheduler problems.
- Troubleshoot Lambda and SQS target permissions.
- Configure and investigate dead-letter queues.
- Understand EventBridge event archives and replay.
- Troubleshoot cross-account event delivery.
- Investigate EventBridge Pipes failures.
- Use CloudWatch metrics, logs, and AWS CLI for incident investigation.
- Apply least-privilege IAM and resource-based permissions.
- Build real-world troubleshooting experience for Cloud Engineering and Cloud Security Engineering roles.

---

## 02. AWS Architecture

### EventBridge Event Routing

```text
              AWS Services / Applications
                          |
                          v
                    Event Producer
                          |
                          v
                   EventBridge Bus
                          |
                          v
                   EventBridge Rule
                          |
                          v
                   Event Pattern
                          |
                  +-------+-------+
                  |               |
                  v               v
                Match          No Match
                  |               |
                  v               v
              Target           No Routing
                  |
          +-------+-------+
          |               |
          v               v
       Lambda            SQS
          |               |
          v               v
       Process          Queue
          |
          v
     CloudWatch Logs
```

### Production Troubleshooting Architecture

```text
             EventBridge Event Bus
                       |
                       v
                  Rule Matching
                       |
                       v
                 Target Invocation
                       |
                 +-----+-----+
                 |           |
                 v           v
              Success      Failure
                 |           |
                 v           v
           Target Service  Retry Policy
                             |
                             v
                      Dead-Letter Queue
                             |
                             v
                      Failure Analysis

       CloudWatch Metrics + Logs + AWS CLI
```

---

## 03. Troubleshooting Labs

| Lab | Troubleshooting Scenario | Main Skills |
|---|---|---|
| 01 | EventBridge Rule Not Triggering | Rule state, event bus, rule matching |
| 02 | Incorrect Event Pattern | JSON patterns, TestEventPattern |
| 03 | Target Invocation Failure | Target configuration, failed invocations |
| 04 | EventBridge Schedule Failure | Scheduler, execution roles, scheduling |
| 05 | EventBridge to Lambda Permission Error | Lambda resource policy, InvokeFunction |
| 06 | EventBridge to SQS Failure | SQS resource policy, SendMessage |
| 07 | Dead-Letter Queue Configuration | Retries, DLQ, failed event recovery |
| 08 | Event Archive and Replay Troubleshooting | Archives, replay, event recovery |
| 09 | EventBridge Cross-Account Event Failure | Event bus resource policies, cross-account IAM |
| 10 | EventBridge Pipes Processing Failure | Pipes, source permissions, target errors |

### Lab 01 — EventBridge Rule Not Triggering

**Scenario:** An application publishes events, but the EventBridge rule does not trigger.

**Troubleshooting Focus:**

- Rule state.
- Correct event bus.
- Rule configuration.
- Event publishing.
- Rule matching.
- CloudWatch metrics.
- Root cause identification.

**Expected Outcome:** Restore normal rule matching and verify target delivery.

### Lab 02 — Incorrect Event Pattern

**Scenario:** Events are published successfully but do not match the EventBridge rule.

**Troubleshooting Focus:**

- Event pattern JSON.
- Event source.
- Detail type.
- Detail attributes.
- Case-sensitive matching.
- TestEventPattern API.
- Pattern correction.

**Expected Outcome:** Identify and correct the event pattern mismatch.

### Lab 03 — Target Invocation Failure

**Scenario:** EventBridge matches an event but fails to invoke its configured target.

**Troubleshooting Focus:**

- Rule target configuration.
- Target ARN.
- Service availability.
- Authorization.
- Invocation metrics.
- Retry behavior.
- Failed invocation investigation.

**Expected Outcome:** Identify why the target invocation failed and restore successful delivery.

### Lab 04 — EventBridge Schedule Failure

**Scenario:** An automated scheduled task does not execute as expected.

**Troubleshooting Focus:**

- EventBridge Scheduler.
- Schedule state.
- Cron and rate expressions.
- Time zones.
- Flexible time windows.
- Execution role.
- Target permissions.
- Failed schedule invocations.

**Expected Outcome:** Correct the schedule configuration or permissions and verify the target executes.

### Lab 05 — EventBridge to Lambda Permission Error

**Scenario:** An EventBridge rule matches events, but Lambda invocation fails.

**Troubleshooting Focus:**

- Lambda resource-based permissions.
- `lambda:InvokeFunction`.
- `events.amazonaws.com`.
- EventBridge rule ARN.
- Lambda execution role versus invocation policy.
- CloudWatch Logs.
- Authorization remediation.

**Expected Outcome:** Restore EventBridge invocation permissions and verify Lambda processing.

### Lab 06 — EventBridge to SQS Failure

**Scenario:** EventBridge matches an event but cannot send it to an SQS queue.

**Troubleshooting Focus:**

- SQS queue policies.
- `sqs:SendMessage`.
- EventBridge service principal.
- `aws:SourceArn`.
- Destination ARN.
- CloudWatch invocation failures.
- SQS delivery verification.

**Expected Outcome:** Repair destination authorization and verify the event arrives in SQS.

### Lab 07 — Dead-Letter Queue Configuration

**Scenario:** EventBridge cannot deliver events to a target and failed messages need investigation or recovery.

**Troubleshooting Focus:**

- Target retry policy.
- SQS dead-letter queue.
- DLQ resource policy.
- FailedInvocations.
- InvocationsSentToDLQ.
- Delivery error metadata.
- Failed event recovery.

**Expected Outcome:** Configure a working target DLQ, reproduce an invocation failure, inspect the error metadata, and verify the recovery procedure.

### Lab 08 — Event Archive and Replay Troubleshooting

**Scenario:** EventBridge events must be recovered after a downstream integration problem.

**Troubleshooting Focus:**

- EventBridge archives.
- Archive configuration.
- Event retention.
- Replay configuration.
- Replay status.
- Event patterns.
- Event recovery.
- Duplicate processing considerations.

**Expected Outcome:** Investigate archive and replay configuration, then verify that archived events can be replayed to an intended event bus.

### Lab 09 — EventBridge Cross-Account Event Failure

**Scenario:** An application in one AWS account cannot successfully route events to an EventBridge bus in another account.

**Troubleshooting Focus:**

- Cross-account event buses.
- Event bus resource policies.
- `events:PutEvents`.
- AWS account IDs.
- Cross-account IAM permissions.
- Target bus configuration.
- CloudWatch metrics.
- Secure event routing.

**Expected Outcome:** Diagnose cross-account authorization and configuration problems and restore event delivery.

**Note:** This lab requires two authorized AWS accounts to reproduce a genuine cross-account integration. A single-account simulation cannot prove cross-account authorization behavior.

### Lab 10 — EventBridge Pipes Processing Failure

**Scenario:** EventBridge Pipes cannot reliably process events from a source and deliver them to a target.

**Troubleshooting Focus:**

- EventBridge Pipes architecture.
- Source configuration.
- IAM execution roles.
- Source read permissions.
- Target invocation permissions.
- Pipe state and StateReason.
- Batch processing.
- Error handling.
- CloudWatch monitoring.

**Expected Outcome:** Diagnose a failed pipe, correct its permissions or configuration, and verify end-to-end processing.

---

## 04. Repository Structure

```text
aws-eventbridge-troubleshooting-labs/
│
├── README.md
│
├── 01-eventbridge-rule-not-triggering/
│   └── README.md
│
├── 02-incorrect-event-pattern/
│   └── README.md
│
├── 03-target-invocation-failure/
│   └── README.md
│
├── 04-eventbridge-schedule-failure/
│   └── README.md
│
├── 05-eventbridge-to-lambda-permission-error/
│   └── README.md
│
├── 06-eventbridge-to-sqs-failure/
│   └── README.md
│
├── 07-dead-letter-queue-configuration/
│   └── README.md
│
├── 08-event-archive-and-replay-troubleshooting/
│   └── README.md
│
├── 09-eventbridge-cross-account-event-failure/
│   └── README.md
│
└── 10-eventbridge-pipes-processing-failure/
    └── README.md
```

Each folder will contain a detailed production incident report with the practical procedures, investigation, remediation, verification, security analysis, and cleanup.

---

## 05. Troubleshooting Methodology

Every lab follows a consistent incident response process.

```text
1. Understand the production scenario
               |
               v
2. Create dedicated AWS resources
               |
               v
3. Establish a healthy baseline
               |
               v
4. Inject a controlled failure
               |
               v
5. Reproduce the incident
               |
               v
6. Collect troubleshooting evidence
               |
               v
7. Investigate the root cause
               |
               v
8. Apply targeted remediation
               |
               v
9. Verify successful recovery
               |
               v
10. Review security and monitoring
               |
               v
11. Clean up temporary resources
```

### Investigation Principles

- Do not assume successful event publishing means successful target invocation.
- Check whether the rule matched before investigating the destination.
- Distinguish a disabled rule from an incorrect event pattern.
- Inspect target permissions separately from event bus permissions.
- Verify the exact source and destination ARNs.
- Use CloudWatch evidence when available.
- Preserve configuration evidence before modifying resources.
- Avoid granting broad IAM permissions as a shortcut.
- Verify recovery through actual target behavior.

---

## 06. AWS Services and Tools

| Service or Tool | Purpose |
|---|---|
| Amazon EventBridge | Event routing and rules |
| EventBridge Scheduler | Scheduled automation |
| EventBridge Pipes | Source-to-target integrations |
| AWS Lambda | Serverless event processing |
| Amazon SQS | Queue targets and DLQs |
| AWS IAM | Access control |
| AWS STS | Identity verification |
| Amazon CloudWatch | Metrics and logs |
| AWS CLI v2 | Resource administration |
| WSL2 Ubuntu | Linux troubleshooting environment |
| Bash | Automation and command execution |
| jq | JSON parsing and policy inspection |
| Python | Event processing where required |

---

## 07. EventBridge Monitoring

EventBridge rule investigations commonly involve CloudWatch metrics such as:

| Metric | Purpose |
|---|---|
| MatchedEvents | Events matching rules |
| TriggeredRules | Rules triggered by matching events |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDLQ | Events delivered to configured DLQs |
| InvocationsFailedToBeSentToDLQ | Failed attempts to write to DLQs |

Metric availability and dimensions depend on the specific EventBridge feature and resource configuration.

### Important Troubleshooting Difference

```text
Event Published
      |
      v
Did Rule Match?
      |
      +---- No ----> Check Rule State / Event Pattern
      |
     Yes
      |
      v
Was Target Invocation Successful?
      |
      +---- No ----> Check Target ARN / IAM / DLQ
      |
     Yes
      |
      v
Check Target Application Processing
```

---

## 08. Cloud Security Engineering Considerations

### Least Privilege

Use IAM policies that grant only required EventBridge and target actions.

### Resource-Based Policies

Understand policies on EventBridge event buses, Lambda functions, and SQS queues.

### Event Bus Authorization

Restrict who can publish events to custom and cross-account event buses.

### Target Permissions

Verify appropriate service principals, execution roles, and resource permissions.

### Dead-Letter Queues

Use DLQs when failed target deliveries must be preserved for investigation and recovery.

### Monitoring and Auditability

Use CloudWatch and relevant CloudTrail events to identify changes to rules, targets, policies, schedules, and pipes.

### Event Data Protection

Avoid placing secrets or unnecessary sensitive information inside event payloads.

### Recovery and Idempotency

Design event consumers to handle duplicates when events are retried or replayed.

### Infrastructure as Code

Use Terraform or CloudFormation to deploy EventBridge resources consistently in production.

---

## 09. Cost Management

Labs are designed to use minimal AWS resources.

Potential AWS charges depend on:

- Custom event publications.
- EventBridge Scheduler usage.
- EventBridge Pipes processing.
- Event archive storage and replay.
- Lambda requests and duration.
- SQS API requests.
- CloudWatch Logs and metrics.

### Cost Safety Rules

- Use small fabricated event payloads.
- Avoid unnecessary continuous schedules.
- Keep event archives and replay workloads bounded.
- Delete unused schedules, rules, pipes, and targets.
- Remove temporary event buses and IAM roles.
- Clean up queues and logs after completing each lab.

---

## 10. Lab Documentation Standard

Every lab README will contain:

- Incident metadata.
- Production business scenario.
- Architecture.
- Relevant AWS concepts.
- Prerequisites and safety.
- AWS CLI configuration.
- Healthy baseline.
- Fault injection.
- Incident reproduction.
- Evidence collection.
- Investigation.
- Root cause analysis.
- Five Whys.
- Remediation.
- Verification.
- CloudWatch monitoring.
- IAM and security considerations.
- Cost analysis.
- Resource cleanup.
- Interview questions and answers.
- Repository structure.
- Lessons learned.

Each practical exercise will be completed before documenting its final incident report.

---

## 11. Career Skills Demonstrated

This repository develops skills relevant to:

- Cloud Engineer.
- Cloud Operations Engineer.
- Cloud Security Engineer.
- DevOps Engineer.
- Platform Engineer.
- Infrastructure Engineer.
- Site Reliability Engineer.

### Technical Skills

- Event-driven AWS architecture.
- EventBridge rule troubleshooting.
- Event-pattern validation.
- Serverless integration.
- AWS IAM policy evaluation.
- Lambda invocation troubleshooting.
- SQS target permissions.
- Scheduled automation troubleshooting.
- EventBridge Pipes operations.
- Cross-account AWS integration.
- CloudWatch observability.
- Incident investigation.
- Root cause analysis.
- Production remediation.
- Linux and AWS CLI troubleshooting.

---

## 12. Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [Troubleshooting Amazon EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [EventBridge Event Patterns](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-patterns.html)
- [EventBridge Rules](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rules.html)
- [EventBridge Scheduler Troubleshooting](https://docs.aws.amazon.com/scheduler/latest/UserGuide/troubleshooting.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [EventBridge Archives and Replay](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-archive.html)
- [EventBridge Pipes Troubleshooting](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-error-troubleshooting.html)
- [AWS CLI — EventBridge](https://docs.aws.amazon.com/cli/latest/reference/events/)
- [Amazon EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)

---

## Final Goal

The goal of this repository is to build practical, production-oriented Amazon EventBridge troubleshooting experience.

After completing the 10 labs, engineers should be better prepared to diagnose event-routing failures, investigate permission errors, restore integrations, configure reliable event recovery, and explain their troubleshooting decisions in technical interviews.

**Key principle:** Successful event publication, successful rule matching, successful target invocation, and successful application processing are separate stages. Effective troubleshooting verifies each stage independently.
