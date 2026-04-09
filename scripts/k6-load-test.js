import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const baseUrl = __ENV.BASE_URL || 'http://localhost:8000';
const maxTokens = Number(__ENV.MAX_TOKENS || '128');
const timeoutSeconds = Number(__ENV.TIMEOUT_SECONDS || '30');
const thinkTimeSeconds = Number(__ENV.THINK_TIME_SECONDS || '0.1');

const prompts = [
  'Explain batching in an inference server in one paragraph.',
  'Summarize backpressure handling for API queues.',
  'Describe why request deadlines matter for LLM serving.',
  'Give a short explanation of micro-batching tradeoffs.',
  'Write two sentences about latency versus throughput.',
  'What is the difference between a GPU and a CPU for deep learning?',
  'Explain transformer attention in simple terms.',
  'Describe the role of a tokenizer in a language model pipeline.',
  'What are the trade-offs of quantizing a large language model?',
  'Give a brief explanation of speculative decoding.',
  'Why does padding affect batch inference efficiency?',
  'Describe one way to reduce memory usage during model inference.',
];

const generationSuccessRate = new Rate('generation_success_rate');
const generationLatency = new Trend('generation_latency', true);

export const options = {
  scenarios: {
    generate: {
      executor: 'ramping-vus',
      startVUs: Number(__ENV.START_VUS || '1'),
      gracefulRampDown: __ENV.GRACEFUL_RAMP_DOWN || '15s',
      stages: [
        {
          duration: __ENV.STAGE_1_DURATION || '30s',
          target: Number(__ENV.STAGE_1_TARGET || '5'),
        },
        {
          duration: __ENV.STAGE_2_DURATION || '60s',
          target: Number(__ENV.STAGE_2_TARGET || '20'),
        },
        {
          duration: __ENV.STAGE_3_DURATION || '60s',
          target: Number(__ENV.STAGE_3_TARGET || '40'),
        },
        {
          duration: __ENV.STAGE_4_DURATION || '60s',
          target: Number(__ENV.STAGE_4_TARGET || '60'),
        },
        {
          duration: __ENV.STAGE_5_DURATION || '30s',
          target: Number(__ENV.STAGE_5_TARGET || '0'),
        },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.10'],
    http_req_duration: ['p(50)<3000', 'p(90)<8000', 'p(95)<12000'],
    generation_success_rate: ['rate>0.90'],
    generation_latency: ['p(50)<3000', 'p(90)<8000', 'p(95)<12000', 'avg<5000'],
  },
};

export function setup() {
  const healthResponse = http.get(`${baseUrl}/health`);
  check(healthResponse, {
    'health endpoint is available': (response) => response.status === 200,
  });

  const metricsResponse = http.get(`${baseUrl}/metrics`);
  check(metricsResponse, {
    'metrics endpoint is available': (response) => response.status === 200,
    'metrics include latency percentiles': (response) => {
      const body = response.json();
      return typeof body.latency_seconds.p95 === 'number';
    },
  });

  return { baseUrl };
}

export default function (data) {
  const prompt = prompts[Math.floor(Math.random() * prompts.length)];
  const payload = JSON.stringify({
    prompt,
    max_tokens: maxTokens,
    timeout_seconds: timeoutSeconds,
  });

  const response = http.post(`${data.baseUrl}/generate`, payload, {
    headers: { 'Content-Type': 'application/json' },
    tags: { endpoint: 'generate' },
    timeout: `${Math.ceil(timeoutSeconds + 5)}s`,
  });

  generationLatency.add(response.timings.duration);

  const passed = check(response, {
    'generate returns 200': (result) => result.status === 200,
    'generate response has backend': (result) => {
      if (result.status !== 200) {
        return false;
      }
      const body = result.json();
      return typeof body.backend === 'string' && body.backend.length > 0;
    },
    'generate response has text': (result) => {
      if (result.status !== 200) {
        return false;
      }
      const body = result.json();
      return typeof body.response === 'string';
    },
  });

  generationSuccessRate.add(passed);
  sleep(thinkTimeSeconds);
}