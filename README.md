# Lambda + DynamoDB CRUD API

A minimal REST API for the `employee-details` table (or any single-table use
case), designed to run as an AWS Lambda function behind API Gateway. The same
handler code runs locally (via a small Flask wrapper) and in AWS — nothing is
duplicated between the two.

## How it works

API Gateway forwards every request to one Lambda function
(`src.app.lambda_handler`), which routes on the request path:

| Route     | Method | Query string                  | Body                      | DynamoDB op |
|-----------|--------|--------------------------------|----------------------------|-------------|
| `/create` | POST   | -                               | full item as JSON          | `put_item`  |
| `/read`   | GET    | `employee_id=<id>` (optional)  | -                           | `get_item` if key given, else `scan` (other params become filters) |
| `/update` | PUT    | `employee_id=<id>` (required)  | fields to change as JSON   | `update_item` |
| `/delete` | DELETE | `employee_id=<id>` (required)  | -                           | `delete_item` |

## Project layout

```
src/
  app.py      # Lambda handler + routing + request/response shaping
  crud.py     # DynamoDB create/read/update/delete logic
  db.py       # boto3 DynamoDB resource/table (cached across warm invocations)
  config.py   # env-var driven configuration
  logger.py   # shared logging setup
local/
  local_server.py  # Flask wrapper that calls src.app.lambda_handler directly
events/         # sample API Gateway events for `sam local invoke`
tests/          # pytest + moto (mocked DynamoDB)
template.yaml   # AWS SAM template (Lambda + API Gateway + DynamoDB table)
samconfig.toml  # saved `sam deploy` settings
```

---

## Part 1 — Run and test locally

### Prerequisites

- Python 3.11+ (project targets the Lambda `python3.12` runtime)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (to run DynamoDB Local)
- AWS CLI (`aws --version`) — only needed to create the table in DynamoDB Local; no AWS account/credentials required for this part

### 1. Create a virtualenv and install dependencies

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

### 2. Start DynamoDB Local

DynamoDB Local is a downloadable version of DynamoDB that runs entirely on
your machine — no AWS account or internet access needed after the image is
pulled.

```powershell
docker run -d --name dynamodb-local -p 8001:8000 amazon/dynamodb-local
```

We map it to host port **8001** (not 8000) so it doesn't collide with the
local Flask server below.

### 3. Create the table

```powershell
aws dynamodb create-table `
  --table-name employee-details `
  --attribute-definitions AttributeName=employee_id,AttributeType=S `
  --key-schema AttributeName=employee_id,KeyType=HASH `
  --billing-mode PAY_PER_REQUEST `
  --endpoint-url http://localhost:8001 `
  --region us-east-1
```

(DynamoDB Local doesn't check AWS credentials, but the AWS CLI still requires
*some* value to be configured — `aws configure` once with any dummy
access key/secret if you've never run the CLI before.)

Verify it exists:

```powershell
aws dynamodb list-tables --endpoint-url http://localhost:8001 --region us-east-1
```

### 4. Configure environment variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env` so it points at DynamoDB Local:

```
AWS_REGION=us-east-1
TABLE_NAME=employee-details
PRIMARY_KEY=employee_id
LOG_LEVEL=INFO
DYNAMODB_ENDPOINT_URL=http://localhost:8001
AWS_ACCESS_KEY_ID=local
AWS_SECRET_ACCESS_KEY=local
```

### 5. Run the local server

```powershell
python local/local_server.py
```

This starts a Flask app on `http://localhost:8000` that wraps
`src.app.lambda_handler` directly — the exact same function Lambda calls in
AWS. Leave this running in its own terminal window.

If you also have something else on port 8000, override it:

```powershell
$env:PORT = "8010"
python local/local_server.py
```

### 6. Test it

**From the browser** — only `GET /read` can be tested by typing a URL directly
into the address bar (browsers only issue GET requests for plain navigation):

```
http://localhost:8000/read?employee_id=1
```

You'll see the JSON response rendered in the page. To exercise `POST`,
`PUT`, and `DELETE` from a browser, open DevTools (F12) → Console on any tab
and run `fetch()`:

```js
// create
fetch("http://localhost:8000/create", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ employee_id: "1", name: "Ada Lovelace", department: "Engineering" }),
}).then(r => r.json()).then(console.log);

// update
fetch("http://localhost:8000/update?employee_id=1", {
  method: "PUT",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ department: "Platform" }),
}).then(r => r.json()).then(console.log);

// delete
fetch("http://localhost:8000/delete?employee_id=1", { method: "DELETE" })
  .then(r => r.json()).then(console.log);
```

(A browser extension like Postman, Insomnia, or the VS Code "Thunder Client"
extension is a friendlier way to do this repeatedly than pasting into
DevTools every time.)

**From PowerShell:**

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/create" -Method POST `
  -Body '{"employee_id": "1", "name": "Ada Lovelace", "department": "Engineering"}' `
  -ContentType "application/json"

Invoke-RestMethod -Uri "http://localhost:8000/read?employee_id=1" -Method GET

Invoke-RestMethod -Uri "http://localhost:8000/update?employee_id=1" -Method PUT `
  -Body '{"department": "Platform"}' -ContentType "application/json"

Invoke-RestMethod -Uri "http://localhost:8000/delete?employee_id=1" -Method DELETE
```

**With real curl** (`curl.exe`, not the PowerShell `curl` alias):

```powershell
curl.exe -X POST http://localhost:8000/create -H "Content-Type: application/json" -d "{\"employee_id\": \"1\", \"name\": \"Ada\"}"
curl.exe "http://localhost:8000/read?employee_id=1"
```

### 7. Run the automated test suite

Tests use `moto` to mock DynamoDB in-process, so no Docker container, AWS
account, or network access is needed:

```powershell
pytest
```

### 8. (Optional) Test through `sam local` instead of Flask

If you install the [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html),
you can invoke the function through a simulated Lambda + API Gateway
environment, which is closer to how it behaves in AWS:

```powershell
sam build
sam local invoke EmployeeApiFunction --event events/create.json
sam local start-api
```

### 9. Clean up local resources

```powershell
docker stop dynamodb-local
docker rm dynamodb-local
```

---

## Part 2 — Deploy to AWS

### Prerequisites

1. **An AWS account** with permissions to create Lambda functions, API
   Gateway REST APIs, DynamoDB tables, IAM roles, CloudFormation stacks, and
   an S3 bucket (SAM uses S3 to stage deployment artifacts).
2. **AWS CLI v2** installed — [download](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html).
3. **AWS SAM CLI** installed — [download](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).
   SAM wraps CloudFormation and knows how to package/build Python Lambda
   dependencies for you.
4. Docker Desktop running (SAM uses a Docker container to build Lambda
   dependencies in an environment matching the real Lambda runtime).

### Step 1 — Configure AWS credentials

If you haven't already:

```powershell
aws configure
```

You'll be prompted for:
- **AWS Access Key ID** / **AWS Secret Access Key** — from IAM (Console →
  IAM → your user → Security credentials → Create access key). Prefer using
  an IAM user or SSO profile scoped down for this project rather than a
  root account key.
- **Default region** — e.g. `us-east-1`
- **Default output format** — `json` is fine

Verify it works:

```powershell
aws sts get-caller-identity
```

This should print your AWS account ID and IAM user/role ARN.

### Step 2 — Build

From the project root:

```powershell
sam build
```

This reads `template.yaml`, installs `requirements.txt` into a Lambda-shaped
build folder (`.aws-sam/build/`) inside a Docker container matching the
`python3.12` Lambda runtime, and packages the function code.

### Step 3 — Deploy (guided, first time)

```powershell
sam deploy --guided
```

You'll be walked through a series of prompts (defaults shown are already
saved in `samconfig.toml`, so pressing Enter accepts sensible values):

| Prompt | What to enter |
|---|---|
| Stack Name | `lambda-dynamo-employee-api` (or press Enter to accept) |
| AWS Region | `us-east-1` (or your preferred region) |
| Parameter `TableName` | `employee-details` (press Enter for default) |
| Parameter `PrimaryKeyName` | `employee_id` (press Enter for default) |
| Parameter `LogLevel` | `INFO` (press Enter for default) |
| Confirm changes before deploy | `Y` — review the change set before it applies |
| Allow SAM CLI IAM role creation | `Y` — required, since this stack creates an execution role for the Lambda |
| Disable rollback | `N` — keep automatic rollback on failure |
| Save arguments to samconfig.toml | `Y` — so future `sam deploy` runs don't need `--guided` |

SAM will then:
1. Upload the built function code to an S3 bucket it manages
2. Create a CloudFormation change set (a preview of what will be created/changed)
3. Ask you to confirm — type `y`
4. Provision the stack: the `employee-details` DynamoDB table, the Lambda
   function, its IAM execution role (scoped to just that table via
   `DynamoDBCrudPolicy`), and an API Gateway REST API with the four routes

This takes a few minutes the first time. When it finishes, look for the
`Outputs` section printed to the terminal — it includes `ApiUrl`, something
like:

```
https://abc123xyz.execute-api.us-east-1.amazonaws.com/Prod
```

### Step 4 — Test the deployed API

```powershell
$API = "https://abc123xyz.execute-api.us-east-1.amazonaws.com/Prod"

Invoke-RestMethod -Uri "$API/create" -Method POST `
  -Body '{"employee_id": "1", "name": "Ada Lovelace", "department": "Engineering"}' `
  -ContentType "application/json"

Invoke-RestMethod -Uri "$API/read?employee_id=1" -Method GET

Invoke-RestMethod -Uri "$API/update?employee_id=1" -Method PUT `
  -Body '{"department": "Platform"}' -ContentType "application/json"

Invoke-RestMethod -Uri "$API/delete?employee_id=1" -Method DELETE
```

Or from a browser, `GET` works directly:

```
https://abc123xyz.execute-api.us-east-1.amazonaws.com/Prod/read?employee_id=1
```

### Step 5 — View logs in CloudWatch

Every request is logged (see [Logging](#logging) below). To tail them:

```powershell
sam logs --stack-name lambda-dynamo-employee-api --tail
```

Or in the AWS Console: **CloudWatch → Log groups →
`/aws/lambda/<function-name>`** (the exact function name is in the stack's
`Outputs` / `Resources`, or run `aws lambda list-functions` and look for one
matching `lambda-dynamo-employee-api`).

### Step 6 — Redeploy after code changes

```powershell
sam build
sam deploy
```

No `--guided` needed again — settings are saved in `samconfig.toml`.

### Step 7 — Tear down (avoid ongoing charges)

DynamoDB with `PAY_PER_REQUEST` billing and a low-traffic Lambda/API Gateway
setup cost very little at rest, but to fully remove everything:

```powershell
sam delete --stack-name lambda-dynamo-employee-api
```

This deletes the CloudFormation stack — the Lambda function, API Gateway
API, IAM role, and **the DynamoDB table (and its data)**. Confirm you don't
need the data before running this.

---

## Logging

All modules log through `src.logger.get_logger`, which configures a single
`StreamHandler` writing structured `timestamp | level | logger | message`
lines to stdout. In Lambda, stdout is automatically captured by CloudWatch
Logs, so no extra wiring is needed. Control verbosity with the `LOG_LEVEL`
env var (`DEBUG`, `INFO`, `WARNING`, `ERROR`) — set it as a Lambda
environment variable (already wired via `template.yaml`'s `LogLevel`
parameter) or in `.env` locally. Each request is logged with its
`request_id` (the real Lambda `aws_request_id` in AWS, `local-debug` when
running locally) so a single request's log lines can be traced end to end.
