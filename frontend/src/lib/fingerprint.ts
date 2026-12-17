import FingerprintJS from "@fingerprintjs/fingerprintjs";

export interface BrowserFingerprintResult {
  visitorId: string;
  source: "web_fingerprintjs" | "server_fallback";
  confidence?: number;
}

/**
 * Captures probabilistic browser fingerprint via @fingerprintjs/fingerprintjs v5 (npm MIT).
 * Note: This is a probabilistic browser signal, NOT hardware identity or IMEI.
 */
export async function getBrowserFingerprint(): Promise<BrowserFingerprintResult> {
  try {
    const fp = await FingerprintJS.load();
    const result = await fp.get();
    return {
      visitorId: result.visitorId,
      source: "web_fingerprintjs",
      confidence: result.confidence?.score,
    };
  } catch {
    return {
      visitorId: `web_fallback_${navigator.userAgent.length}_${screen.width}x${screen.height}`,
      source: "server_fallback",
    };
  }
}
