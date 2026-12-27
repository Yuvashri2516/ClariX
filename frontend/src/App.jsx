import React from 'react';
import { useAuth } from './context/AuthContext.jsx';
import Sidebar from './components/layout/Sidebar.jsx';
import TopBar from './components/layout/TopBar.jsx';
import ToastNotifications from './components/common/ToastNotifications.jsx';
import AuthPage from './portals/AuthPage.jsx';
import ClientWorkspace from './portals/ClientWorkspace.jsx';
import SupportAgentWorkspace from './portals/SupportAgentWorkspace.jsx';
import ReviewerWorkspace from './portals/ReviewerWorkspace.jsx';
import AdminWorkspace from './portals/AdminWorkspace.jsx';

export default function App() {
  const { isAuthenticated, user } = useAuth();

  if (!isAuthenticated) {
    return (
      <>
        <AuthPage />
        <ToastNotifications />
      </>
    );
  }

  const role = user?.role || 'support_agent';

  return (
    <div className="min-h-screen flex bg-cx-bg text-cx-primary">
      <Sidebar />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1440px] w-full mx-auto">
          {role === 'client' && <ClientWorkspace />}
          {role === 'support_agent' && <SupportAgentWorkspace />}
          {role === 'reviewer' && <ReviewerWorkspace />}
          {role === 'company_admin' && <AdminWorkspace />}
        </main>
      </div>

      <ToastNotifications />
    </div>
  );
}
