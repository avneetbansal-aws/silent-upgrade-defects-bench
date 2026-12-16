"""Amazon Bedrock Converse wrapper with token accounting."""
import time

import boto3
from botocore.config import Config


class LLM:
    def __init__(self, model_id, region="us-west-2", profile=None, max_tokens=12000):
        session = boto3.Session(profile_name=profile) if profile else boto3.Session()
        self.client = session.client(
            "bedrock-runtime", region_name=region,
            config=Config(retries={"max_attempts": 8, "mode": "adaptive"},
                          read_timeout=600))
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def chat(self, messages, system):
        t0 = time.time()
        r = self.client.converse(
            modelId=self.model_id,
            system=[{"text": system}],
            messages=[{"role": m["role"], "content": [{"text": m["text"]}]}
                      for m in messages],
            inferenceConfig={"temperature": 0, "maxTokens": self.max_tokens},
        )
        u = r.get("usage", {})
        self.input_tokens += u.get("inputTokens", 0)
        self.output_tokens += u.get("outputTokens", 0)
        self.calls += 1
        text = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
        return text, time.time() - t0

    def usage(self):
        return {"model": self.model_id, "calls": self.calls,
                "input_tokens": self.input_tokens, "output_tokens": self.output_tokens}
