export interface HealthResponse { status: 'ok' }
export interface ReadinessResponse { status: 'ready' | 'not_ready' }

export interface ModelStatus {
  model_id: string;
  display_name: string;
  task: string;
  version: string;
  architecture: string;
  checkpoint_epoch?: number | null;
  threshold?: number | null;
  input_contract: {
    file_format: string;
    shape: [number, number, number];
    dtype: string;
    channel_order: string[];
  };
  research_use_limitation: string;
  status: 'ready' | 'unavailable';
}

export interface ValidationResponse {
  status: 'valid';
  detected_format: 'tiff';
  height: number;
  width: number;
  channels: number;
  dtype: 'uint8';
  compatible: true;
}

export interface ComponentMeasurement {
  x: number;
  y: number;
  width: number;
  height: number;
  centroid_x: number;
  centroid_y: number;
  area_pixels: number;
}

interface QuantitativeAnalysis {
  total_image_pixels: number;
  positive_pixels: number;
  positive_area_percentage: number;
  connected_component_count: number;
  largest_component_pixels: number | null;
  components: ComponentMeasurement[];
  components_truncated: boolean;
  maximum_model_score: number;
  mean_positive_model_score: number | null;
}

interface PNGImage {
  encoding: 'base64';
  media_type: 'image/png';
  data: string;
}

export interface PredictionResponse {
  request_id: string;
  model_id: string;
  model_version: string;
  checkpoint_epoch: number;
  threshold: number;
  height: number;
  width: number;
  channels: number;
  inference_time_ms: number;
  binary_mask: PNGImage;
  flair_image: PNGImage;
  overlay_image: PNGImage;
  probability_map_visualization: PNGImage & { scaling: 'uint8_round_score_times_255' };
  quantitative_analysis: QuantitativeAnalysis;
  research_use_disclaimer: string;
}
