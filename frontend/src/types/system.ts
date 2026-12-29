export interface ApiSuccess<Payload> {
  success: true
  data: Payload
  error: null
}

export interface ApiError {
  success: false
  data: null
  error: { code: string; message: string }
}

export interface Health {
  status: 'ok'
}

export interface SystemInfo {
  project_name: string
  project_version: string
  python_version: string
  opencv_version: string
  numpy_version: string
  sift_available: boolean
  environment: string
}
