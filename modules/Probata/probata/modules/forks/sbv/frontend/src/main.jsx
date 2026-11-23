import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import axios from 'axios'
import 'bootstrap/dist/css/bootstrap.min.css'
import './index.css'
import { AuthProvider } from './contexts/AuthContext'
import { ThemeProvider } from './contexts/ThemeContext'
import App from './App.jsx'
import Login from './components/Login.jsx'
import PrintView from './components/PrintView.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'
import { installIntakePins, intakePins, intakeSearch } from './intake.js'

// Configure axios to include credentials with all requests
axios.defaults.withCredentials = true
// A page opened with Intake pins reads the stored generation they name (see intake.js)
installIntakePins(axios, import.meta.env.VITE_API_URL || 'http://localhost:8085/api')

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/conversation/:address/print" element={
              // Printing reads the SQLite imports only; an Intake page goes back to its conversations
              intakePins ? <Navigate to={'/' + intakeSearch()} replace /> : (
                <ProtectedRoute>
                  <PrintView />
                </ProtectedRoute>
              )
            } />
            <Route path="/*" element={
              <ProtectedRoute>
                <App />
              </ProtectedRoute>
            } />
          </Routes>
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  </StrictMode>,
)
