import React, { useState, useEffect } from 'react';
import { Sidebar } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { OverviewPage } from './pages/OverviewPage';
import { AnalyzeImagePage } from './pages/AnalyzeImagePage';
import { EncryptProtectPage } from './pages/EncryptProtectPage';
import { VerifyDecryptPage } from './pages/VerifyDecryptPage';
import { HistoryAuditPage } from './pages/HistoryAuditPage';
import { SimulationLabPage } from './pages/SimulationLabPage';
import { AnalysisResponse, EncryptResponse, SystemStatus } from './types';
import { api } from './services/api';

export const App: React.FC = () => {
  const [activePage, setActivePage] = useState<string>('overview');
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [currentAnalysis, setCurrentAnalysis] = useState<AnalysisResponse | null>(null);
  const [lastPackage, setLastPackage] = useState<EncryptResponse | null>(null);
  const [pendingPackageId, setPendingPackageId] = useState('');

  const loadStatus = async () => {
    try {
      const data = await api.getStatus();
      setStatus(data);
    } catch (err) {
      console.error('Failed to load system status:', err);
    }
  };

  useEffect(() => {
    api.getStatus()
      .then(setStatus)
      .catch((err: unknown) => console.error('Failed to load system status:', err));
  }, []);

  const handleSelectPastAnalysis = async (analysisId: string) => {
    try {
      const anl = await api.getAnalysis(analysisId);
      setCurrentAnalysis(anl);
      setActivePage('analyze');
    } catch (err) {
      console.error('Failed to load past analysis:', err);
    }
  };

  const getPageTitle = () => {
    switch (activePage) {
      case 'overview':
        return { title: 'Overview', subtitle: 'Your image privacy workspace' };
      case 'analyze':
        return { title: 'Protect an image', subtitle: 'Choose an image, review private areas, and protect it' };
      case 'encrypt':
        return { title: 'Protect an image', subtitle: 'Choose what to protect and save a secure copy' };
      case 'verify':
        return { title: 'Decrypt an image', subtitle: 'Restore a protected image using its package' };
      case 'history':
        return { title: 'Your files', subtitle: 'Review images processed in this workspace' };
      case 'simulation':
        return { title: 'Simulation lab', subtitle: 'Watch synthetic security scenarios run step by step' };
      default:
        return { title: 'ImageShieldX', subtitle: 'Adaptive Image Security Framework' };
    }
  };

  const pageInfo = getPageTitle();

  return (
    <div className="flex h-[100dvh] w-screen overflow-hidden bg-[#f3f7f4]">
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        status={status}
      />

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Header
          title={pageInfo.title}
          subtitle={pageInfo.subtitle}
          status={status}
          onRefresh={loadStatus}
        />

        <main className="min-h-0 flex-1 overflow-y-auto">
          <div key={activePage} className="page-enter">
          {activePage === 'overview' && (
            <OverviewPage setActivePage={setActivePage} status={status} />
          )}
          {activePage === 'analyze' && (
            <AnalyzeImagePage
              currentAnalysis={currentAnalysis}
              setCurrentAnalysis={setCurrentAnalysis}
              setLastPackage={setLastPackage}
              setActivePage={setActivePage}
              onDecryptPackage={(packageId) => {
                setPendingPackageId(packageId);
                setActivePage('verify');
              }}
            />
          )}
          {activePage === 'encrypt' && (
            <EncryptProtectPage
              currentAnalysis={currentAnalysis}
              setCurrentAnalysis={setCurrentAnalysis}
              setActivePage={setActivePage}
              lastPackage={lastPackage}
              setLastPackage={setLastPackage}
              onDecryptPackage={(packageId) => {
                setPendingPackageId(packageId);
                setActivePage('verify');
              }}
            />
          )}
          {activePage === 'verify' && (
            <VerifyDecryptPage
              currentAnalysis={currentAnalysis}
              setCurrentAnalysis={setCurrentAnalysis}
              lastPackage={lastPackage}
              initialPackageId={pendingPackageId}
              setActivePage={setActivePage}
            />
          )}
          {activePage === 'history' && (
            <HistoryAuditPage
              onSelectAnalysis={handleSelectPastAnalysis}
              onDecryptPackage={(packageId) => {
                setPendingPackageId(packageId);
                setActivePage('verify');
              }}
            />
          )}
          {activePage === 'simulation' && <SimulationLabPage />}
          </div>
        </main>
      </div>
    </div>
  );
};

export default App;
