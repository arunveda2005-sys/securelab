import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { LogOut, Shield, Activity, FileText } from 'lucide-react'

const Navbar = () => {
    const { user, logout } = useAuth()
    const navigate = useNavigate()

    const handleLogout = () => {
        logout()
        navigate('/login')
    }

    return (
        <nav className="bg-white shadow-lg border-b">
            <div className="container mx-auto px-4">
                <div className="flex justify-between items-center h-16">
                    <Link to="/" className="flex items-center space-x-2">
                        <Shield className="h-8 w-8 text-primary-600" />
                        <span className="text-xl font-bold text-gray-900">SecureLab</span>
                    </Link>

                    {user && (
                        <div className="flex items-center space-x-6">
                            <Link
                                to="/"
                                className="flex items-center space-x-1 text-gray-700 hover:text-primary-600"
                            >
                                <Activity className="h-4 w-4" />
                                <span>Dashboard</span>
                            </Link>

                            <Link
                                to="/reports"
                                className="flex items-center space-x-1 text-gray-700 hover:text-primary-600"
                            >
                                <FileText className="h-4 w-4" />
                                <span>Reports</span>
                            </Link>

                            {user.role === 'PATIENT' && (
                                <Link
                                    to="/analytics"
                                    className="flex items-center space-x-1 text-gray-700 hover:text-primary-600"
                                >
                                    <Activity className="h-4 w-4" />
                                    <span>Analytics</span>
                                </Link>
                            )}

                            <div className="flex items-center space-x-4">
                                <span className="text-sm text-gray-600">
                                    {user.full_name} ({user.role})
                                </span>
                                <button
                                    onClick={handleLogout}
                                    className="flex items-center space-x-1 text-gray-700 hover:text-red-600"
                                >
                                    <LogOut className="h-4 w-4" />
                                    <span>Logout</span>
                                </button>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </nav>
    )
}

export default Navbar