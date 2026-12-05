import {
  AnalysisResponse,
  EncryptResponse,
  DecryptReconstructResponse,
  RoiItem,
  SimulationScenario,
  SimulationRunResult,
  SystemStatus,
  OverviewMetrics,
  SampleCard,
  AnalysisHistoryItem
} from '../types';

const API_BASE = '/api';

export const api = {
  // Health & Status
  getStatus: async (): Promise<SystemStatus> => {
    const res = await fetch(`${API_BASE}/health/status`);
    if (!res.ok) throw new Error('Failed to fetch system status');
    return res.json();
  },

  // Samples
  getSamples: async (): Promise<SampleCard[]> => {
    const res = await fetch(`${API_BASE}/analyze/samples`);
    if (!res.ok) throw new Error('Failed to fetch sample cards');
    return res.json();
  },

  analyzeSample: async (sampleName: string): Promise<AnalysisResponse> => {
    const res = await fetch(`${API_BASE}/analyze/sample/${sampleName}`, { method: 'POST' });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Analysis failed' }));
      throw new Error(err.detail || 'Analysis failed');
    }
    return res.json();
  },

  // Upload & Analyze
  analyzeUpload: async (file: File): Promise<AnalysisResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/analyze/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload analysis failed' }));
      throw new Error(err.detail || 'Upload analysis failed');
    }
    return res.json();
  },

  getAnalysis: async (analysisId: string): Promise<AnalysisResponse> => {
    const res = await fetch(`${API_BASE}/analyze/${analysisId}`);
    if (!res.ok) throw new Error('Analysis record not found');
    return res.json();
  },

  updateAnalysisRois: async (analysisId: string, rois: RoiItem[]): Promise<AnalysisResponse> => {
    const res = await fetch(`${API_BASE}/analyze/${analysisId}/rois`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rois })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to update regions' }));
      throw new Error(err.detail || 'Failed to update regions');
    }
    return res.json();
  },

  // Selective Encryption & Packaging
  encryptAndPackage: async (
    analysisId: string,
    policy: string = 'standard',
    customRoiIds?: string[],
    blockSize: number = 32,
    passphrase?: string
  ): Promise<EncryptResponse> => {
    const res = await fetch(`${API_BASE}/crypto/encrypt`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        analysis_id: analysisId,
        policy,
        custom_roi_ids: customRoiIds,
        block_size: blockSize,
        passphrase: passphrase || undefined
      })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Encryption failed' }));
      throw new Error(err.detail || 'Encryption failed');
    }
    return res.json();
  },

  // Authorized Decryption & Lossless Reconstruction
  reconstructImage: async (
    packageId: string,
    recipientPrivateKeyPem?: string,
    passphrase?: string
  ): Promise<DecryptReconstructResponse> => {
    const res = await fetch(`${API_BASE}/reconstruct`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        package_id: packageId,
        recipient_private_key_pem: recipientPrivateKeyPem || undefined,
        passphrase: passphrase || undefined
      })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Reconstruction failed' }));
      throw new Error(err.detail || 'Reconstruction failed');
    }
    return res.json();
  },

  reconstructFromUpload: async (
    packageFile: File,
    protectedImage?: File | null,
    recipientPrivateKeyPem?: string,
    passphrase?: string
  ): Promise<DecryptReconstructResponse> => {
    const formData = new FormData();
    formData.append('package_file', packageFile);
    if (protectedImage) {
      formData.append('protected_image', protectedImage);
    }
    if (recipientPrivateKeyPem) {
      formData.append('recipient_private_key_pem', recipientPrivateKeyPem);
    }
    if (passphrase) {
      formData.append('passphrase', passphrase);
    }
    const res = await fetch(`${API_BASE}/reconstruct/upload`, {
      method: 'POST',
      body: formData
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Package upload decryption failed' }));
      throw new Error(err.detail || 'Package upload decryption failed');
    }
    return res.json();
  },

  // Simulation Lab
  getScenarios: async (): Promise<SimulationScenario[]> => {
    const res = await fetch(`${API_BASE}/simulation/scenarios`);
    if (!res.ok) throw new Error('Failed to load scenarios');
    return res.json();
  },

  runScenario: async (scenarioId: string): Promise<SimulationRunResult> => {
    const res = await fetch(`${API_BASE}/simulation/run/${scenarioId}`, {
      method: 'POST'
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Scenario execution failed' }));
      throw new Error(err.detail || 'Scenario execution failed');
    }
    return res.json();
  },

  // History & Overview Metrics
  getMetrics: async (): Promise<OverviewMetrics> => {
    const res = await fetch(`${API_BASE}/history/metrics`);
    if (!res.ok) throw new Error('Failed to fetch metrics');
    return res.json();
  },

  getAnalysesHistory: async (limit: number = 50): Promise<AnalysisHistoryItem[]> => {
    const res = await fetch(`${API_BASE}/history/analyses?limit=${limit}`);
    if (!res.ok) throw new Error('Failed to fetch history');
    return res.json();
  },

  deleteAnalysis: async (analysisId: string): Promise<any> => {
    const res = await fetch(`${API_BASE}/history/analysis/${analysisId}`, {
      method: 'DELETE'
    });
    if (!res.ok) throw new Error('Delete failed');
    return res.json();
  }
};
