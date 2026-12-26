import { useAuth } from "./api";
import Auth from "./Auth";
import Dashboard from "./Dashboard";

export default function App() {
  const token = useAuth((s) => s.token);
  const reset = location.pathname === "/reset";
  return token && !reset ? <Dashboard /> : <Auth />;
}
