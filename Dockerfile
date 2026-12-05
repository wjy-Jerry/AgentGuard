FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml ./
COPY agentguard ./agentguard
RUN python -m pip install --no-cache-dir .
COPY datasets ./datasets
RUN mkdir /results && chown 65532:65532 /results
USER 65532:65532
ENTRYPOINT ["agentguard"]
CMD ["evaluate", "datasets/holdout.json", "--output", "/results/holdout.json", "--require-policy-pass"]
