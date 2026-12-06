import { Capacitor } from '@capacitor/core';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { TenantProvider } from './context/TenantContext';
import { AuthProvider } from './context/AuthContext';
import { TemplateProvider } from './context/TemplateContext';
import { SidebarProvider } from './context/SidebarContext';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { useNativeBackButton } from './hooks/useNativeBackButton';
import { useNativeStaffPush } from './hooks/useNativeStaffPush';
import { useAuth } from './hooks/useAuth';
import { tenantBasePath } from './config/internalTenant';

// Pages
import { Landing } from './pages/Landing';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { ChatPage } from './pages/ChatPage';
import { UserLandingPage } from './pages/UserLandingPage';
import { Dashboard } from './pages/Dashboard';
import { Customers } from './pages/Customers';
import { ClientsRoute } from './pages/ClientsRoute';
import { PartnersRoute } from './pages/PartnersRoute';
import { CobrosRoute } from './pages/CobrosRoute';
import { Conversations } from './pages/Conversations';
import { ConversationView } from './pages/ConversationView';
import { Records } from './pages/Records';
import { Reports } from './pages/Reports';
import { Modules } from './pages/Modules';
import { Users } from './pages/Users';
import { SettingsRoute } from './pages/SettingsRoute';
import { Share } from './pages/Share';

/** Registra el push nativo del staff una vez autenticado. Vive adentro de
 * AuthProvider (necesita useAuth()) — no renderiza nada. */
function NativeStaffPushRegistrar() {
  const { isAuthenticated } = useAuth();
  useNativeStaffPush(isAuthenticated);
  return null;
}

const isNativeApp = Capacitor.isNativePlatform();

function App() {
  useNativeBackButton();

  return (
    // En la URL interna del apex (`intellify.pro/<slug>/…`) el SPA se monta con
    // ese prefijo como basename: todos los Link/useNavigate existentes quedan
    // prefijados sin tocarlos. En los dominios por Host el basename es undefined.
    <Router basename={tenantBasePath() || undefined}>
      <TenantProvider>
        <AuthProvider>
          <TemplateProvider>
            <SidebarProvider>
              <NativeStaffPushRegistrar />
              <Routes>
                {/* Rutas públicas — en la app nativa (staff) no hay landing pública,
                    la raíz debe ir directo al login (ver App.tsx isNativeApp) */}
                <Route path="/" element={isNativeApp ? <Navigate to="/login" replace /> : <Landing />} />
                <Route path="/login" element={<Login />} />
                <Route path="/registro" element={<Register />} />
                <Route path="/register" element={<Register />} />
                <Route path="/chat/c/:channelId" element={<ChatPage />} />
                <Route path="/chat/:botId" element={<ChatPage />} />
                <Route path="/u/:username" element={<UserLandingPage />} />

                {/* Backoffice de tenant — admin y operativo */}
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Dashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/customers"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Customers />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/clients"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo', 'partner']}>
                      <ClientsRoute />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/clients/:clientId"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo', 'partner']}>
                      <ClientsRoute />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/partners"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <PartnersRoute />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/partners/:partnerId"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <PartnersRoute />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/cobros"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <CobrosRoute />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/records"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Records />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/reports"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Reports />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/conversations"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Conversations />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/conversations/:id"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <ConversationView />
                    </ProtectedRoute>
                  }
                />

                {/* Sólo UsuarioAdmin */}
                <Route
                  path="/modules"
                  element={
                    <ProtectedRoute roles={['admin']}>
                      <Modules />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/users"
                  element={
                    <ProtectedRoute roles={['admin']}>
                      <Users />
                    </ProtectedRoute>
                  }
                />

                {/* Ajustes de cuenta — admin y operativo */}
                <Route
                  path="/settings"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <SettingsRoute />
                    </ProtectedRoute>
                  }
                />

                {/* Compartir datos + link de chat por WhatsApp — admin y operativo */}
                <Route
                  path="/compartir"
                  element={
                    <ProtectedRoute roles={['admin', 'operativo']}>
                      <Share />
                    </ProtectedRoute>
                  }
                />

                {/* Redirect por defecto */}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </SidebarProvider>
          </TemplateProvider>
        </AuthProvider>
      </TenantProvider>
    </Router>
  );
}

export default App;
