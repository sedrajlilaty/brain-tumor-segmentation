import type { HealthResponse, ModelStatus, PredictionResponse, ReadinessResponse, ValidationResponse } from './contracts';

type Guard<T> = (value: unknown) => value is T;
type Fields = Record<string, unknown>;

const isRecord = (value: unknown): value is Fields =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
const isString = (value: unknown): value is string => typeof value === 'string';
const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const isInteger = (value: unknown): value is number => Number.isInteger(value);
const isNullable = (value: unknown, check: Guard<number>) => value === null || check(value);
const hasFields = (value: Fields, keys: string[], check: (item: unknown) => boolean) =>
  keys.every(key => check(value[key]));

function isModel(value: unknown): value is ModelStatus {
  if (!isRecord(value) || !isRecord(value.input_contract)) return false;
  const input = value.input_contract;
  return hasFields(value, ['model_id', 'display_name', 'task', 'version', 'architecture', 'research_use_limitation'], isString)
    && (value.status === 'ready' || value.status === 'unavailable')
    && (value.checkpoint_epoch === undefined || isNullable(value.checkpoint_epoch, isInteger))
    && (value.threshold === undefined || isNullable(value.threshold, isNumber))
    && hasFields(input, ['file_format', 'dtype'], isString)
    && Array.isArray(input.shape) && input.shape.length === 3 && input.shape.every(isInteger)
    && Array.isArray(input.channel_order) && input.channel_order.every(isString);
}

function isValidation(value: unknown): value is ValidationResponse {
  return isRecord(value) && value.status === 'valid' && value.detected_format === 'tiff'
    && value.dtype === 'uint8' && value.compatible === true
    && hasFields(value, ['height', 'width', 'channels'], isInteger);
}

function isPng(value: unknown): value is Fields {
  return isRecord(value) && value.encoding === 'base64' && value.media_type === 'image/png'
    && isString(value.data) && value.data.startsWith('iVBORw0KGgo');
}

function isPrediction(value: unknown): value is PredictionResponse {
  if (!isRecord(value) || !isRecord(value.quantitative_analysis)) return false;
  const analysis = value.quantitative_analysis;
  return hasFields(value, ['request_id', 'model_id', 'model_version', 'research_use_disclaimer'], isString)
    && hasFields(value, ['checkpoint_epoch', 'width', 'height', 'channels'], isInteger)
    && hasFields(value, ['inference_time_ms', 'threshold'], isNumber)
    && hasFields(value, ['binary_mask', 'flair_image', 'overlay_image'], isPng)
    && isPng(value.probability_map_visualization)
    && value.probability_map_visualization.scaling === 'uint8_round_score_times_255'
    && hasFields(analysis, ['total_image_pixels', 'positive_pixels', 'connected_component_count'], isInteger)
    && hasFields(analysis, ['positive_area_percentage', 'maximum_model_score'], isNumber)
    && isNullable(analysis.largest_component_pixels, isInteger)
    && isNullable(analysis.mean_positive_model_score, isNumber)
    && typeof analysis.components_truncated === 'boolean'
    && Array.isArray(analysis.components) && analysis.components.every(component =>
      isRecord(component) && hasFields(component, ['x', 'y', 'width', 'height', 'area_pixels'], isInteger)
      && hasFields(component, ['centroid_x', 'centroid_y'], isNumber));
}

type ErrorKind = 'http' | 'network' | 'timeout' | 'cancelled' | 'unexpected';

export class ApiError extends Error {
  constructor(
    readonly kind: ErrorKind,
    message: string,
    readonly status?: number,
    readonly retryAfter?: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const base = (import.meta.env.VITE_API_BASE_URL?.trim() || '/api/v1').replace(/\/+$/, '');

async function request<T>(
  path: string,
  guard: (value: unknown, status: number) => value is T,
  { signal, body, timeoutMs = 5000, acceptedStatus }: {
    signal?: AbortSignal;
    body?: FormData;
    timeoutMs?: number;
    acceptedStatus?: number;
  } = {},
): Promise<T> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timer = setTimeout(abort, timeoutMs);
  if (signal?.aborted) abort();
  signal?.addEventListener('abort', abort, { once: true });

  try {
    const response = await fetch(base + path, {
      method: body ? 'POST' : 'GET',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      body,
      signal: controller.signal,
    });
    const isSuccess = response.ok || response.status === acceptedStatus;
    let data: unknown;
    try {
      data = await response.json();
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
    if (!isSuccess) {
      throw new ApiError('http',
        isRecord(data) && isString(data.detail) ? data.detail : `HTTP ${response.status}`,
        response.status, response.headers.get('Retry-After') ?? undefined);
    }
    if (!guard(data, response.status)) {
      throw new ApiError('unexpected', 'Unexpected API response.', response.status);
    }
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (signal?.aborted) throw new ApiError('cancelled', 'Request cancelled.');
    if (controller.signal.aborted) throw new ApiError('timeout', 'Request timed out.');
    throw new ApiError('network', 'Unable to reach the API.');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

function uploadBody(file: File) {
  const body = new FormData();
  body.set('file', file);
  return body;
}

export const api = {
  health: (signal?: AbortSignal) =>
    request('/health', (data, status): data is HealthResponse =>
      status === 200 && isRecord(data) && data.status === 'ok', { signal }),
  readiness: (signal?: AbortSignal) =>
    request('/ready', (data, status): data is ReadinessResponse =>
      isRecord(data) && ((status === 200 && data.status === 'ready') || (status === 503 && data.status === 'not_ready')),
    { signal, acceptedStatus: 503 }),
  models: (signal?: AbortSignal) =>
    request('/models', (data): data is ModelStatus[] =>
      Array.isArray(data) && data.every(isModel), { signal }),
  validate: (file: File, signal?: AbortSignal) =>
    request('/segmentation/validate', isValidation, { signal, body: uploadBody(file), timeoutMs: 10000 }),
  predict: (file: File, signal?: AbortSignal) =>
    request('/segmentation/predict', isPrediction, { signal, body: uploadBody(file), timeoutMs: 60000 }),
};
