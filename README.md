# AI-Powered IICS Code Review Automation

**Version 1 | AWS Lambda + Amazon Bedrock | AI-Assisted Code Review**

Reviewing Informatica Intelligent Cloud Services (IICS) assets manually can take hours or even days. This project makes the first review easier by using **Python, AWS Lambda, and Amazon Bedrock** to identify potential issues in exported IICS assets and present structured findings for a human reviewer.

> **Important:** This is an **advisory review tool**, not an automated approval system. The IICS code review team makes the final decision on every finding.

## Why this project?

Before deploying IICS assets, reviewers need to examine mappings, taskflows, and connections for coding standards, configuration issues, performance considerations, and error-handling practices.

Doing this manually is time-consuming, especially for complex assets. The goal of this project is to **reduce repetitive checks, provide faster initial feedback, and help reviewers focus on issues that need expert judgment**.

## What does it do?

- **Reviews exported IICS assets:** Supports mappings, taskflows, and connections submitted for review.
- **Extracts useful metadata:** Python parses the uploaded XML and identifies information relevant to code review.
- **Runs rule-based checks:** Applies predefined, deterministic checks before AI analysis.
- **Uses AI to assist the review:** AWS Lambda invokes an approved model through Amazon Bedrock to identify potential concerns.
- **Organizes the findings:** Presents results by review area and severity to make them easier to evaluate.
- **Keeps people in control:** Reviewers decide which findings to accept, reject, or act on.

## How it works

```mermaid
flowchart TD
    A[Export an IICS asset] --> B[Upload through HTML interface]
    B --> C[AWS Lambda: Python processing]
    C --> D[Parse XML and run predefined checks]
    D --> E[Amazon Bedrock: AI-assisted review]
    E --> F[Structured findings shown in the interface]
    F --> G[Human reviewer validates and decides]
```

### Step-by-step user journey

1. **Export your asset** from IICS. Select a mapping, taskflow, or connection that needs review.
2. **Upload the exported asset** using the lightweight HTML interface.
3. **Let the backend analyze it.** AWS Lambda runs Python logic to parse relevant XML metadata and perform predefined checks.
4. **Review the AI-assisted results.** Amazon Bedrock helps surface potential issues, grouped into readable findings.
5. **Make the final decision.** An IICS reviewer verifies the results and decides what, if anything, needs to change.

No direct IICS integration is required for this Version 1 workflow: assets are **exported and uploaded manually**.

## Technology stack

| Component | Purpose |
| --- | --- |
| **HTML interface** | Upload exported assets and display review results |
| **Python** | Parse XML metadata and perform deterministic validations |
| **AWS Lambda** | Run the serverless review backend |
| **Amazon Bedrock** | Provide AI model inference for the advisory review |
| **AWS Identity and Access Management (IAM)** | Control access using least-privilege permissions |

The solution is designed around AWS managed services. **Version 1 does not require EC2 or a localhost Streamlit deployment.**

## Getting started

### Prerequisites

Before setting up or using the solution, you will need:

- An AWS environment with permission to configure or invoke **AWS Lambda**.
- Access to an **approved Amazon Bedrock model** in your AWS account and region.
- An **IAM role** with only the permissions needed for the review workflow.
- The solution's **Python Lambda implementation** and **HTML interface**.
- An exported **IICS mapping, taskflow, or connection** for review.

### Setup overview

1. **Prepare the review checklist.** Agree on coding standards, configuration checks, performance considerations, and error-handling rules.
2. **Configure AWS access.** Set up least-privilege IAM permissions and confirm that the intended Bedrock model is available and approved.
3. **Deploy the backend.** Configure the Python-based AWS Lambda review logic.
4. **Connect the interface.** Configure the HTML upload interface to submit assets to the backend and display results.
5. **Test with representative exports.** Compare the tool's findings against reviews performed by experienced IICS reviewers and refine the rules and AI prompts as needed.
6. **Begin a supervised pilot.** Use findings as a pre-check while maintaining human review and approval.

> **Setup note:** The source presentation describes the architecture and workflow, but does not specify repository files, Lambda deployment commands, interface endpoint configuration, or required environment-variable names. Those implementation-specific instructions should be added once the source code and deployment configuration are available.

## What kinds of issues can it help identify?

The initial review focuses on areas such as:

| Review area | What reviewers are looking for |
| --- | --- |
| Coding standards | Alignment with agreed coding conventions |
| Configuration | Potential problems in asset settings or configuration |
| Performance | Areas that may warrant further performance analysis |
| Error handling | Gaps or risks in failure-handling practices |

These are **review categories**, not guarantees that the tool will detect every defect. All findings require human validation.

## Expected benefits

The Version 1 proposal targets an estimated **10–13 reviews per month**. The presentation reports the following manual-review baseline:

| Asset complexity | Typical monthly volume | Current manual review time |
| --- | --- | --- |
| Simple | 3–4 | 1–2 hours per asset |
| Medium | 3–4 | 8–10 hours per asset |
| Complex | 4–5 | 2–3 business days per asset |

The proposed benefits include more consistent preliminary checks, quicker feedback, and less repetitive manual review work.

**Projected savings from the presentation (not yet validated pilot results):**

- **89.5–156 review hours** potentially saved per month.
- **11.2–19.5 business days** potentially released per month, assuming 8 working hours per day.
- **97–99% estimated reduction in processing effort** for the automated portion of the review workflow; this does **not** remove the need for human assessment and approval.

Actual savings should be measured against real asset reviews during the pilot.

## Estimated AWS cost

The presentation provides these **indicative estimates** for 10–13 reviews per month:

| Cost item | Estimate |
| --- | --- |
| AWS setup charge | $0 |
| Monthly total using Claude Sonnet | $3–$5 |
| Monthly total using GPT-OSS-120B | $0.15–$1.20 |
| IAM | No direct service charge |
| AWS Lambda | Expected to be negligible at the projected volume |

**These are estimates, not guaranteed prices.** Actual costs depend on the approved model, AWS region, token usage, execution duration, and usage volume. Check the latest [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) and [AWS Lambda pricing](https://aws.amazon.com/lambda/pricing/) before deployment.

## Version 1 scope and limitations

| Included in Version 1 | Not included in Version 1 |
| --- | --- |
| Manual upload of exported IICS assets | Direct IICS API integration |
| Python/XML-based preliminary checks | Automatic fixes to IICS assets |
| AI-assisted issue identification | Automated production approval |
| Structured findings for human review | CI/CD promotion gates |
| Serverless AWS Lambda + Bedrock workflow | EC2 or localhost Streamlit deployment |

**The dedicated IICS review team remains the final review and approval authority.**

## Security considerations

- Give Lambda only the IAM permissions required for its tasks.
- Use only models approved for the organization's environment.
- Review exported IICS assets for sensitive connection details or credentials before uploading or sharing them.
- Do not commit secrets, customer exports, or confidential configuration data to a public repository.
- Follow your organization's data-handling and approval policies when choosing what to send to an AI model.

## Pilot and validation plan

A controlled rollout is recommended:

1. **Confirm review rules and sample assets.** Build a representative set of IICS exports.
2. **Validate AWS security and model access.** Check IAM policies and approved Bedrock model availability.
3. **Compare results with expert reviews.** Identify missed issues and false positives; refine prompts and checks.
4. **Measure results.** Track review time, usefulness of findings, and reviewer feedback before claiming realized savings.
5. **Keep human oversight.** Continue using the tool as an advisory pre-check, with a reviewer as approver of record.

## Frequently asked questions

**Does this tool replace an IICS reviewer?**  
No. It supports reviewers by performing an initial check. A human reviews the findings and approves the asset.

**Does the tool connect directly to IICS?**  
No. In Version 1, users export assets from IICS and upload them manually.

**Does it deploy or modify IICS assets?**  
No. The workflow identifies potential concerns; it does not automatically change or promote assets.

**Do I need to run Streamlit or EC2?**  
No. The described solution uses a lightweight HTML interface and an AWS Lambda backend.

**Are the time and cost savings guaranteed?**  
No. They are projections that should be checked during the pilot.

---

**Project:** AI-Powered IICS Code Review Automation  
**Version:** 1  
**Developed by:** Soham Adhikari  
**Documentation basis:** *IICS_Code_Review.pptx*

# Deploying the IICS GxP Code Reviewer to AWS Lambda + API Gateway

**Beginner's Guide — enterprise-friendly deployment**

This guide deploys the IICS GxP Code Reviewer as a serverless web application using:

- **AWS Lambda** — runs the Python application
- **Amazon API Gateway HTTP API** — provides the browser-facing HTTPS endpoint
- **Amazon Bedrock** — performs the AI-assisted review
- **Amazon S3** — optional archive for review recordsa
- **GitHub** — recommended source-code repository for organizational review and change control

## What you will end up with

```text
Browser
   |
   | HTTPS
   v
API Gateway HTTP API
   |
   v
AWS Lambda
   |
   +----> Amazon Bedrock
   |
   +----> Amazon S3 (optional)
```

The user opens the API Gateway URL in a browser, selects an IICS XML export, clicks **Review asset**, and receives severity-ranked findings plus a downloadable JSON review record.

## Why API Gateway is used instead of a Lambda Function URL

The first version of this application used a Lambda Function URL with `AuthType = NONE`. That makes the function directly browser-accessible, but it requires a public Lambda resource-based permission whose principal is effectively `*`.

In environments where organizational policy prohibits wildcard principals, that approach may be blocked.

Changing a Lambda Function URL to `AWS_IAM` is not a drop-in browser login solution: normal browser navigation does not create the AWS Signature Version 4 authorization that an IAM-protected Lambda Function URL expects.

The recommended enterprise-friendly pattern for this application is therefore:

```text
Browser -> API Gateway HTTP API -> Lambda -> Bedrock
```

API Gateway invokes the Lambda directly. The Lambda Function URL is **not** used by the application.

> **Important:** If your organization has stricter SCPs, permission boundaries, or mandatory authentication requirements, follow those controls. This guide describes the application deployment pattern; it does not override organizational security policy.

---

# 1. Before you start

You need:

1. An AWS account where you are allowed to create Lambda, API Gateway, and Bedrock resources.
2. The application files:
   - `lambda_function.py`
   - `parser.py`
   - `reviewer.py`
3. An approved Bedrock model ID.
4. A GitHub repository if your organization requires source-code review/storage.
5. Optional: an S3 bucket if you want automatic review-record archival.

Keep the AWS region consistent throughout the deployment. This example uses **US East (N. Virginia) — `us-east-1`**.

---

# 2. Recommended project structure

Store the source code in GitHub, rather than treating the Lambda console as the permanent source repository.

```text
iics-gxp-code-reviewer/
|
+-- lambda_function.py
+-- parser.py
+-- reviewer.py
+-- README.md
+-- .gitignore
```

Do **not** commit:

- AWS access keys or secret keys
- passwords or API secrets
- real client/IICS exports unless explicitly approved
- generated deployment ZIP files unless your organization's process requires them
- local `.env` files

The application should receive configuration through Lambda environment variables rather than hard-coding credentials.

---

# 3. Get the Bedrock Model ID

## 3.1 Set the region

In the AWS Console, select:

**US East (N. Virginia) — `us-east-1`**

Use the same region for Lambda, API Gateway, and Bedrock unless your organization's architecture requires otherwise.

## 3.2 Check model access

Open:

**AWS Console -> Amazon Bedrock**

Then check the model/access area available in your account and confirm that the model you plan to call is enabled for your account.

Depending on the model/account configuration, you may need an approved inference profile or model access request.

## 3.3 Copy the exact model ID

Open the model catalog and copy the exact **Model ID** shown by AWS.

Do not type it from memory.

Examples may look like:

```text
amazon.nova-pro-v1:0
openai.gpt-oss-120b-1:0
```

Your application reads this value from the `BEDROCK_MODEL_ID` environment variable.

## 3.4 Optional sanity check

Use the Bedrock console's supported playground/test experience to confirm that the model can return a response before troubleshooting Lambda.

---

# 4. Create the Lambda function

Open:

**AWS Console -> Lambda -> Create function**

Choose:

- **Author from scratch**
- Function name: `iics-reviewer` (or your organization's approved name)
- Runtime: **Python 3.12**
- Architecture: **x86_64**

## Function URL setting

For this architecture, a Lambda Function URL is **not required**.

Recommended approach:

- Do not enable a Function URL unless your organization specifically needs one.
- The browser-facing endpoint will be provided by API Gateway.

If the function already has a Function URL from an earlier deployment, you can leave it temporarily while migrating, but the application should use the API Gateway URL instead.

Create the function.

---

# 5. Upload the application code

The Lambda deployment package should contain the Python files at the root of the ZIP.

```text
iics-reviewer-lambda.zip
|
+-- lambda_function.py
+-- parser.py
+-- reviewer.py
```

In Lambda:

1. Open the function.
2. Go to **Code**.
3. Choose **Upload from -> .zip file**.
4. Upload the ZIP.
5. Save/deploy the code.

Do not upload the three files one at a time if you are using ZIP deployment. Lambda expects the module files to be available in the deployed package.

---

# 6. Give Lambda permission to call Bedrock

This permission belongs to the **Lambda execution role**. It is different from the permission that lets API Gateway invoke Lambda.

Open:

**Lambda -> your function -> Configuration -> Permissions -> Execution role**

Open the IAM role.

Create an inline policy or use your organization's approved IAM policy.

A minimal conceptual policy is:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": "<APPROVED-BEDROCK-MODEL-ARN>"
    }
  ]
}
```

### About `Resource: "*"`

The original prototype used `Resource: "*"`. In a tightly controlled enterprise account, your organization may prohibit or discourage such broad resource permissions.

Use the narrowest Bedrock resource ARN that your organization's policy allows for the selected model/inference profile.

If your AWS administrators require a particular resource ARN format, follow their approved pattern rather than copying a wildcard from a demo account.

---

# 7. Configure Lambda runtime settings

Open:

**Lambda -> Configuration -> General configuration -> Edit**

Recommended starting values for this application:

| Setting | Value |
|---|---:|
| Memory | `512 MB` |
| Timeout | `2 minutes` |
|

The timeout matters because a Bedrock review can take longer than Lambda's default short timeout.

---

# 8. Configure environment variables

Open:

**Lambda -> Configuration -> Environment variables -> Edit**

Add:

| Key | Value |
|---|---|
| `BEDROCK_MODEL_ID` | Exact approved Bedrock Model ID |

Optional values supported by the application include:

| Key | Purpose |
|---|---|
| `REPORT_BUCKET` | S3 bucket used for review-record archival |
| `MAX_TOKENS` | Maximum model output tokens |
| `MAX_XML_CHARS` | Maximum XML size accepted by the application |
| `LOG_LEVEL` | Logging level |

The source code reads these values from the environment rather than requiring them to be hard-coded. `lambda_function.py` uses `BEDROCK_MODEL_ID` and optionally `REPORT_BUCKET`, while `reviewer.py` reads `BEDROCK_MODEL_ID`, `MAX_TOKENS`, `TEMPERATURE`, and `LOG_LEVEL`.

---

# 9. Test Lambda directly before adding API Gateway

Do this before troubleshooting API Gateway.

Open:

**Lambda -> Test**

Create a test event using an API Gateway HTTP API v2 style GET event:

```json
{
  "version": "2.0",
  "routeKey": "GET /",
  "rawPath": "/",
  "rawQueryString": "",
  "headers": {},
  "requestContext": {
    "http": {
      "method": "GET",
      "path": "/"
    }
  },
  "isBase64Encoded": false
}
```

Run the test.

A successful result should contain:

```text
statusCode: 200
```

and an HTML body.

The application's Lambda handler returns the HTML page for GET requests and processes the review for POST requests.

If this test fails, fix the Lambda first. Do not troubleshoot API Gateway yet.

---

# 10. Create the API Gateway HTTP API

Open:

**AWS Console -> API Gateway -> Create API**

Choose:

**HTTP API -> Build**

Create an API with a name such as:

```text
iics-reviewer-api
```

For the integration, select:

**Lambda**

and select your function:

```text
iics-reviewer
```

Allow API Gateway to invoke the Lambda when AWS presents the permission prompt.

---

# 11. Create the API routes

Go to:

**API Gateway -> your HTTP API -> Routes**

Create these two routes:

```text
GET  /
POST /
```

Both routes should use the same Lambda integration.

You do **not** need routes such as `/review` or `/iics-reviewer` for this application. The Lambda's existing handler already distinguishes GET and POST.

---

# 12. Use payload format version 2.0

Open the Lambda integration details and confirm:

```text
Payload format version: 2.0
```

The application is designed to handle the API Gateway HTTP API v2 event structure.

---

# 13. Create/use the `$default` stage

For a simple HTTP API, `$default` is convenient.

In:

**API Gateway -> Stages**

you can use:

```text
$default
```

with **Automatic Deployment enabled**.

The invoke URL will look approximately like:

```text
https://<api-id>.execute-api.us-east-1.amazonaws.com
```

With `$default`, you normally do not append `/dev` or another stage name to the URL.

---

# 14. Make sure API Gateway can invoke Lambda

This is separate from the Lambda execution role.

API Gateway needs a Lambda **resource-based policy statement** permitting the `apigateway.amazonaws.com` service principal to invoke the function.

In the Lambda console:

**Configuration -> Permissions -> Resource-based policy statements**

The relevant permission should conceptually be:

```json
{
  "Effect": "Allow",
  "Principal": {
    "Service": "apigateway.amazonaws.com"
  },
  "Action": "lambda:InvokeFunction",
  "Resource": "<LAMBDA-FUNCTION-ARN>",
  "Condition": {
    "ArnLike": {
      "AWS:SourceArn": "<SPECIFIC-API-GATEWAY-EXECUTE-API-ARN>"
    }
  }
}
```

### Important for wildcard-restricted organizations

Do not automatically copy a broad example containing `*` into a restricted environment.

If your organization prohibits wildcard ARNs, scope the permission to the exact API/stage/method/route required by your API Gateway configuration.

For example, for an API whose ID is `6kq5h4p1k4`, account/region values must match your actual environment. A narrowly scoped GET permission for a `$default` stage has the conceptual form:

```text
arn:aws:execute-api:us-east-1:<ACCOUNT_ID>:6kq5h4p1k4/$default/GET/
```

A corresponding POST permission has the conceptual form:

```text
arn:aws:execute-api:us-east-1:<ACCOUNT_ID>:6kq5h4p1k4/$default/POST/
```

Use the exact values displayed by your API Gateway console. Do not copy the example account ID from this document into a real environment.

If your organization's control blocks even the API Gateway service principal or the required source ARN, stop and ask the AWS administrator for the approved invocation pattern.

---

# 15. Test the browser UI

Open the API Gateway **Invoke URL** in a browser.

You should see the IICS GxP Code Reviewer page.

The expected UI contains:

- XML file picker
- Asset type selector
- Strictness selector
- XML text area
- **Review asset** button

The browser reads the selected XML file locally and submits its text to the application.

---

# 16. Test a complete review

Use the sample XML file first.

1. Click **Choose File**.
2. Select the `.xml` asset.
3. Leave **Asset type = Auto-detect**.
4. Leave **Strictness = Standard**.
5. Click **Review asset**.
6. Wait for the Bedrock response.
7. Confirm the review findings are displayed.
8. Confirm the JSON review record can be downloaded.

The review flow is:

```text
Browser
   |
   | POST /
   v
API Gateway
   |
   v
Lambda
   |
   +--> parse_iics_asset()
   |
   +--> review_asset()
   |        |
   |        +--> Amazon Bedrock
   |
   +--> build review record
   |
   +--> optional S3 archive
   |
   v
HTML response
```

---

# 17. Optional: archive review records to S3

For audit/evidence purposes, you can automatically persist review records to an S3 bucket.

Create an S3 bucket according to your organization's naming, encryption, retention, and access-control standards.

Keep **Block all public access** enabled unless your approved architecture explicitly requires otherwise.

Then add this Lambda environment variable:

```text
REPORT_BUCKET=<approved-bucket-name>
```

Give the Lambda execution role the minimum S3 permission needed to write the application records, for example:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::<BUCKET-NAME>/reports/*"
    }
  ]
}
```

Use your organization's approved bucket encryption and retention controls.

The application writes records under a date-based `reports/YYYY/MM/DD/` prefix.

---

# 18. Authentication — secure the application before real client data

The first working API Gateway deployment may have no authorizer while you are testing.

Do **not** put real client assets through an unauthenticated endpoint.

For production/internal use, add an approved authentication mechanism at API Gateway.

A common pattern is:

```text
Corporate SSO / approved OIDC provider
             |
            JWT
             |
             v
API Gateway HTTP API
       JWT Authorizer
             |
             v
          Lambda
```

API Gateway HTTP APIs support JWT authorizers.

Before creating a new identity system, ask your AWS/security team whether the organization already has an approved:

- Cognito User Pool
- OIDC identity provider
- corporate SSO integration

Use the organization's approved identity provider rather than creating an isolated application login unless explicitly instructed otherwise.

### Important distinction

Do not try to solve browser authentication by changing the Lambda Function URL to `AWS_IAM`.

`AWS_IAM` protects the **Function URL** and requires properly signed AWS requests. It is not equivalent to a browser login form.

For the architecture in this guide, API Gateway is the browser-facing authentication boundary.

---

# 19. GitHub source-code repository

For organizational review and change control, keep the application source code in the approved GitHub organization.

Recommended repository contents:

```text
iics-gxp-code-reviewer/
|
+-- lambda_function.py
+-- parser.py
+-- reviewer.py
+-- README.md
+-- .gitignore
```

The repository should describe:

- purpose of the application
- AWS architecture
- Lambda function name/environment
- API Gateway API name
- Bedrock model configuration mechanism
- S3 archival configuration, if used
- deployment procedure
- authentication approach
- security considerations
- ownership/approver information according to organizational process

### Source of truth

Once GitHub is established, use this workflow:

```text
Developer change
      |
      v
GitHub pull request / review
      |
      v
Approved merge
      |
      v
Deployment package / CI-CD
      |
      v
Lambda
```

Avoid making permanent production changes only in the Lambda inline editor, because that can cause the deployed code to differ from the reviewed GitHub version.

---

# 20. Updating the application

For a manual ZIP deployment:

1. Modify the source files in the GitHub working copy/local project.
2. Test locally where practical.
3. Commit/push the change to GitHub.
4. Complete the organization's review/approval process.
5. Create a ZIP with the three Python files at the root.
6. Lambda -> Code -> Upload from -> `.zip file`.
7. Save/deploy.
8. Re-test the API Gateway URL.

A future CI/CD pipeline can automate the deployment once your organization approves the pipeline/tooling.

---

# 21. Troubleshooting

## Browser shows `Internal Server Error`

First check whether Lambda was invoked.

Go to:

**Lambda -> Monitor -> Invocations**

If invocations increase, Lambda was reached and you should check CloudWatch logs.

If invocations do not increase, check API Gateway integration and Lambda invoke permission.

## CloudWatch shows `Runtime.UserCodeSyntaxError`

Fix the Python syntax error in the deployed source.

### Special case: JavaScript inside a Python f-string

`lambda_function.py` renders the HTML page using a Python f-string. JavaScript braces inside an f-string must be escaped.

Use:

```python
if (condition) {{
    ...
}}
```

rather than:

```python
if (condition) {
    ...
}
```

Otherwise Python can raise an error such as:

```text
f-string: expecting a valid expression after '{'
```

After fixing it, redeploy the corrected file.

## `Bedrock denied the request`

Check:

1. The Bedrock model/inference profile is approved.
2. `BEDROCK_MODEL_ID` exactly matches the configured model.
3. Lambda's execution role can invoke the selected Bedrock resource.
4. Organization SCPs/permission boundaries do not block the model or region.

## Model not found / validation error

Verify the exact model ID and region.

If the model requires an inference profile, use the exact approved inference profile ID and confirm that your organization's controls allow the regions involved.

## API Gateway returns `Forbidden`

Check whether you attached an authorizer to the route and whether the request contains the required token.

For the initial connectivity test, routes can remain unauthenticated while you verify API Gateway -> Lambda. Do not use that configuration for real client data.

## API Gateway cannot invoke Lambda

Check the Lambda resource-based policy for:

```text
Principal: apigateway.amazonaws.com
Action: lambda:InvokeFunction
```

Then verify the source ARN is scoped to the correct API/stage/method/route.

## Review times out

Check Lambda timeout and memory.

Start with:

```text
Memory: 512 MB
Timeout: 2 minutes
```

Also check asset size. The application has a configurable maximum XML size.

## File picker does not populate the XML box

The browser reads the selected file locally using `FileReader`. If local file reading does not work in the current browser, try another supported browser or paste the XML directly into the text area.

## S3 archival fails but the review works

The application is designed to treat S3 archival as non-blocking. Check the Lambda execution role's `s3:PutObject` permission, bucket name, encryption requirements, and bucket policy.

---

# 22. Monitoring and logs

Use:

**Lambda -> Monitor -> View CloudWatch logs**

The application logs:

- review requests
- Bedrock model ID
- token usage
- Bedrock errors
- unexpected Lambda exceptions

These logs should be reviewed against your organization's logging, retention, and sensitive-data policies.

Avoid logging real client XML content or secrets.

---

# 23. Security checklist before real client use

Before allowing real assets through the application, confirm:

- [ ] Source code is stored in the approved GitHub repository.
- [ ] No secrets are committed to GitHub.
- [ ] The browser uses the API Gateway endpoint, not an unauthenticated Lambda Function URL.
- [ ] API Gateway authentication is configured according to organizational requirements.
- [ ] Lambda invoke permissions are scoped as narrowly as the organization's policy permits.
- [ ] Lambda's Bedrock permissions are scoped to the approved model/resource.
- [ ] S3 is private and configured according to retention/encryption requirements, if used.
- [ ] CloudWatch logging does not expose client XML or secrets.
- [ ] The approved Bedrock model and region are used.
- [ ] The organization has reviewed the data-handling implications of sending asset content to Bedrock.
- [ ] Human review/approval remains in the process where required.

---

# 24. Final architecture

```text
                         +----------------------+
                         | Approved Corporate   |
                         | SSO / OIDC / Cognito |
                         +----------+-----------+
                                    |
                                   JWT
                                    |
                                    v
                         +----------------------+
                         | API Gateway HTTP API |
                         | JWT Authorizer        |
                         +----------+-----------+
                                    |
                                    v
                         +----------------------+
                         | AWS Lambda            |
                         | IICS GxP Reviewer     |
                         +----------+-----------+
                                    |
                      +-------------+-------------+
                      |                           |
                      v                           v
               +--------------+            +-------------+
               | Amazon       |            | Amazon S3   |
               | Bedrock      |            | Optional    |
               +--------------+            +-------------+
```

The application code remains in GitHub, Lambda remains the runtime, API Gateway is the browser-facing entry point, Bedrock performs the AI review, and S3 can hold the review record when approved by the organization's security/audit process.

---

# 25. Quick deployment checklist

For a fresh deployment, the shortest sequence is:

```text
1. Create/obtain GitHub repository
2. Confirm Bedrock model access
3. Create Lambda (Python 3.12)
4. Upload lambda_function.py + parser.py + reviewer.py
5. Configure Lambda execution-role Bedrock permission
6. Set BEDROCK_MODEL_ID
7. Set Lambda memory/timeout
8. Test Lambda directly
9. Create API Gateway HTTP API
10. Add GET / -> Lambda
11. Add POST / -> Lambda
12. Use payload format 2.0
13. Use $default stage with automatic deployment
14. Ensure API Gateway can invoke Lambda
15. Open the API Gateway invoke URL
16. Run a sample review
17. Configure S3 archival if required
18. Add approved API Gateway authentication before real client use
19. Use GitHub as the source of truth for future changes
```

---

## Notes for this project

The reference implementation separates responsibilities cleanly:

- `lambda_function.py` handles the web UI, HTTP request/response flow, optional S3 archival, and review-record rendering.
- `parser.py` performs deterministic IICS XML parsing and pre-scan checks.
- `reviewer.py` builds the review prompt and calls Amazon Bedrock through the Converse API.

This separation allows the API Gateway migration/authentication work to happen without changing the core parser/reviewer logic.
