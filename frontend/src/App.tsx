import { Navigate, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import { useLiveEvents } from "./hooks/useLiveEvents";
import Alerts from "./pages/Alerts";
import Anomalies from "./pages/Anomalies";
import Logs from "./pages/Logs";
import Overview from "./pages/Overview";
import ServiceDetail from "./pages/ServiceDetail";
import Services from "./pages/Services";
import System from "./pages/System";

export default function App() {
  const live = useLiveEvents();

  return (
    <Layout liveStatus={live.status}>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/logs" element={<Logs />} />
        <Route path="/services" element={<Services />} />
        <Route path="/services/:service" element={<ServiceDetail />} />
        <Route path="/anomalies" element={<Anomalies />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/system" element={<System />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
