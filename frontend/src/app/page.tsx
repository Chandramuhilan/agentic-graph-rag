'use client';

import { useState } from 'react';
import Navigation from '@/components/Navigation';
import Dashboard from '@/components/Dashboard';
import DocumentUpload from '@/components/DocumentUpload';
import QueryInterface from '@/components/QueryInterface';

export default function Home() {
  const [currentView, setCurrentView] = useState('dashboard');

  const renderCurrentView = () => {
    switch (currentView) {
      case 'dashboard':
        return <Dashboard />;
      case 'upload':
        return <DocumentUpload />;
      case 'query':
        return <QueryInterface />;
      case 'settings':
        return (
          <div className="p-6">
            <h2 className="text-2xl font-bold mb-4">Settings</h2>
            <p className="text-gray-600">Settings panel coming soon...</p>
          </div>
        );
      default:
        return <Dashboard />;
    }
  };

  return (
    <main className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            <h1 className="text-2xl font-bold text-gray-900">
              Agentic Graph RAG
            </h1>
          </div>
        </div>
      </header>

      <Navigation currentView={currentView} onViewChange={setCurrentView} />

      <div className="max-w-7xl mx-auto">
        {renderCurrentView()}
      </div>
    </main>
  );
}