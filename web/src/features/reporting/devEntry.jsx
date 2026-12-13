// TEMPORARY: mounts this screen at /reporting.html until Seat 5 adds routing.
import React from 'react';
import { createRoot } from 'react-dom/client';
import { ReportingPage } from './ReportingPage.jsx';

createRoot(document.getElementById('root')).render(<ReportingPage />);
