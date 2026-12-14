/**
 * Presentation-only viewer-mode detection.
 *
 * The public demo is served from pulselog.duckdns.org, while local admin
 * access and local development use localhost/other hostnames. This check only
 * changes what the frontend renders; server-side access restrictions and API
 * authorization remain the source of truth.
 */
export const PUBLIC_VIEWER_HOSTNAME = "pulselog.duckdns.org";

export function isPublicViewerHost(hostname: string): boolean {
  return hostname.trim().toLowerCase() === PUBLIC_VIEWER_HOSTNAME;
}

export function isPublicViewerMode(
  location: Pick<Location, "hostname"> = window.location,
): boolean {
  return isPublicViewerHost(location.hostname);
}
