import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "./client";
import type { AlertFilters, DetectionConfig, LogFilters } from "./types";

const LIVE_INTERVAL = 5_000;

export function useOverview(windowSeconds: number) {
  return useQuery({
    queryKey: ["overview", windowSeconds],
    queryFn: () => api.overview(windowSeconds),
    refetchInterval: LIVE_INTERVAL,
  });
}

export function useTimeseries(
  windowSeconds: number,
  bucketSeconds: number,
  service?: string,
) {
  return useQuery({
    queryKey: ["timeseries", windowSeconds, bucketSeconds, service],
    queryFn: () => api.timeseries(windowSeconds, bucketSeconds, service),
    refetchInterval: LIVE_INTERVAL,
  });
}

export function useServices(windowSeconds: number) {
  return useQuery({
    queryKey: ["services", windowSeconds],
    queryFn: () => api.services(windowSeconds),
    refetchInterval: LIVE_INTERVAL,
  });
}

export function useAnomalies() {
  return useQuery({
    queryKey: ["anomalies"],
    queryFn: api.anomalies,
    refetchInterval: LIVE_INTERVAL,
  });
}

export function useLogs(filters: LogFilters, live = true) {
  return useQuery({
    queryKey: ["logs", filters],
    queryFn: () => api.logs(filters),
    refetchInterval: live ? 3_000 : false,
    placeholderData: keepPreviousData,
  });
}

export function useAlerts(filters: AlertFilters) {
  return useQuery({
    queryKey: ["alerts", filters],
    queryFn: () => api.alerts(filters),
    refetchInterval: LIVE_INTERVAL,
    placeholderData: keepPreviousData,
  });
}

export function useAlertStats() {
  return useQuery({
    queryKey: ["alertStats"],
    queryFn: api.alertStats,
    refetchInterval: LIVE_INTERVAL,
  });
}

export function useConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: api.config,
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 10_000,
  });
}

export function useNotificationSettings() {
  return useQuery({
    queryKey: ["notificationSettings"],
    queryFn: api.notificationSettings,
    refetchInterval: 10_000,
  });
}

export function useUpdateNotificationSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: { enabled: boolean; updated_by?: string }) =>
      api.updateNotificationSettings(payload),
    onSuccess: (data) => {
      queryClient.setQueryData(["notificationSettings"], data);
    },
  });
}

export function useSystemInfo() {
  return useQuery({
    queryKey: ["systemInfo"],
    queryFn: api.systemInfo,
    refetchInterval: 10_000,
  });
}

export function useAcknowledgeAlert() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.acknowledgeAlert(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
      queryClient.invalidateQueries({ queryKey: ["alertStats"] });
      queryClient.invalidateQueries({ queryKey: ["overview"] });
    },
  });
}

export function useUpdateConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: Partial<DetectionConfig>) => api.updateConfig(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["config"] });
      queryClient.invalidateQueries({ queryKey: ["anomalies"] });
      queryClient.invalidateQueries({ queryKey: ["services"] });
      queryClient.invalidateQueries({ queryKey: ["overview"] });
    },
  });
}
