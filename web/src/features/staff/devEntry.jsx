// TEMPORARY: mounts the staff screen for /staff.html until Seat 5 adds routing.
import React from 'react';
import { createRoot } from 'react-dom/client';
import { StaffQueuePage } from './StaffQueuePage.jsx';

createRoot(document.getElementById('root')).render(<StaffQueuePage />);
