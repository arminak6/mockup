# Mockup Studio

Install Docker with Compose, start Docker, and open a terminal in the cloned project folder.

For AI generation, create `aws_credentials.json` in the project folder. See [AWS Bedrock credential setup](backend/README.md#aws-credentials-and-access).

```sh
docker compose up --build
```

**Demo without AWS**

```sh
docker compose run --build --rm --no-deps --service-ports -e UI_MODE=demo frontend
```

Open [http://localhost:8501](http://localhost:8501).
