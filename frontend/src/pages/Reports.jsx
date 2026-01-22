import React, { useState, useEffect } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { Upload, Download, FileText, Calendar, User } from 'lucide-react'
import axios from 'axios'

const Reports = () => {
    const { user } = useAuth()
    const [reports, setReports] = useState([])
    const [loading, setLoading] = useState(true)
    const [uploadForm, setUploadForm] = useState({
        patient_id: '',
        test_type: '',
        test_date: '',
        file: null
    })
    const [uploading, setUploading] = useState(false)
    const [patients, setPatients] = useState([])

    useEffect(() => {
        fetchReports()
        if (user.role === 'LAB') {
            fetchPatients()
        }
    }, [user.role])

    const fetchReports = async () => {
        try {
            const response = await axios.get('/api/reports/my-reports')
            setReports(response.data)
        } catch (error) {
            console.error('Error fetching reports:', error)
        } finally {
            setLoading(false)
        }
    }

    const fetchPatients = async () => {
        // In a real app, you'd have an endpoint to get patients
        // For now, we'll just use a placeholder
        setPatients([
            { id: 1, full_name: 'John Doe', email: 'john@example.com' },
            { id: 2, full_name: 'Jane Smith', email: 'jane@example.com' }
        ])
    }

    const handleUpload = async (e) => {
        e.preventDefault()
        setUploading(true)

        try {
            const formData = new FormData()
            formData.append('patient_id', uploadForm.patient_id)
            formData.append('test_type', uploadForm.test_type)
            formData.append('test_date', uploadForm.test_date)
            formData.append('file', uploadForm.file)

            await axios.post('/api/reports/upload', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data'
                }
            })

            setUploadForm({
                patient_id: '',
                test_type: '',
                test_date: '',
                file: null
            })
            fetchReports()
            alert('Report uploaded successfully!')
        } catch (error) {
            alert('Error uploading report: ' + (error.response?.data?.detail || error.message))
        } finally {
            setUploading(false)
        }
    }

    const handleDownload = async (reportId) => {
        try {
            // Get download token
            const tokenResponse = await axios.get(`/api/reports/${reportId}/download-token`)
            const { download_token } = tokenResponse.data

            // Download file
            const downloadResponse = await axios.get(
                `/api/reports/${reportId}/download?token=${download_token}`,
                { responseType: 'blob' }
            )

            // Create download link
            const url = window.URL.createObjectURL(new Blob([downloadResponse.data]))
            const link = document.createElement('a')
            link.href = url
            link.setAttribute('download', `report_${reportId}.pdf`)
            document.body.appendChild(link)
            link.click()
            link.remove()
            window.URL.revokeObjectURL(url)
        } catch (error) {
            alert('Error downloading report: ' + (error.response?.data?.detail || error.message))
        }
    }

    if (loading) {
        return (
            <div className="flex justify-center items-center h-64">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
            </div>
        )
    }

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <h1 className="text-3xl font-bold text-gray-900">Lab Reports</h1>
            </div>

            {/* Upload Form (Lab users only) */}
            {user.role === 'LAB' && (
                <div className="bg-white rounded-lg shadow p-6">
                    <h2 className="text-lg font-medium text-gray-900 mb-4">Upload New Report</h2>
                    <form onSubmit={handleUpload} className="space-y-4">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700">Patient</label>
                                <select
                                    value={uploadForm.patient_id}
                                    onChange={(e) => setUploadForm({ ...uploadForm, patient_id: e.target.value })}
                                    required
                                    className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 focus:outline-none focus:ring-primary-500 focus:border-primary-500"
                                >
                                    <option value="">Select Patient</option>
                                    {patients.map(patient => (
                                        <option key={patient.id} value={patient.id}>
                                            {patient.full_name} ({patient.email})
                                        </option>
                                    ))}
                                </select>
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700">Test Type</label>
                                <input
                                    type="text"
                                    value={uploadForm.test_type}
                                    onChange={(e) => setUploadForm({ ...uploadForm, test_type: e.target.value })}
                                    required
                                    className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 focus:outline-none focus:ring-primary-500 focus:border-primary-500"
                                    placeholder="e.g., Blood Test, X-Ray"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700">Test Date</label>
                                <input
                                    type="datetime-local"
                                    value={uploadForm.test_date}
                                    onChange={(e) => setUploadForm({ ...uploadForm, test_date: e.target.value })}
                                    required
                                    className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 focus:outline-none focus:ring-primary-500 focus:border-primary-500"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700">Report File</label>
                                <input
                                    type="file"
                                    accept=".pdf,.jpg,.jpeg,.png"
                                    onChange={(e) => setUploadForm({ ...uploadForm, file: e.target.files[0] })}
                                    required
                                    className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 focus:outline-none focus:ring-primary-500 focus:border-primary-500"
                                />
                            </div>
                        </div>

                        <button
                            type="submit"
                            disabled={uploading}
                            className="flex items-center space-x-2 bg-primary-600 text-white px-4 py-2 rounded-md hover:bg-primary-700 disabled:opacity-50"
                        >
                            <Upload className="h-4 w-4" />
                            <span>{uploading ? 'Uploading...' : 'Upload Report'}</span>
                        </button>
                    </form>
                </div>
            )}

            {/* Reports List */}
            <div className="bg-white rounded-lg shadow">
                <div className="px-6 py-4 border-b border-gray-200">
                    <h2 className="text-lg font-medium text-gray-900">
                        {user.role === 'PATIENT' ? 'My Reports' : 'Uploaded Reports'}
                    </h2>
                </div>
                <div className="p-6">
                    {reports.length > 0 ? (
                        <div className="space-y-4">
                            {reports.map((report) => (
                                <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                                    <div className="flex items-center space-x-4">
                                        <FileText className="h-8 w-8 text-primary-600" />
                                        <div>
                                            <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                            <div className="flex items-center space-x-4 text-sm text-gray-600">
                                                <div className="flex items-center space-x-1">
                                                    <Calendar className="h-4 w-4" />
                                                    <span>Test: {new Date(report.test_date).toLocaleDateString()}</span>
                                                </div>
                                                <div className="flex items-center space-x-1">
                                                    <User className="h-4 w-4" />
                                                    <span>Uploaded: {new Date(report.created_at).toLocaleDateString()}</span>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => handleDownload(report.id)}
                                        className="flex items-center space-x-2 bg-primary-600 text-white px-4 py-2 rounded-md hover:bg-primary-700"
                                    >
                                        <Download className="h-4 w-4" />
                                        <span>Download</span>
                                    </button>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="text-center py-8">
                            <FileText className="mx-auto h-12 w-12 text-gray-400" />
                            <h3 className="mt-2 text-sm font-medium text-gray-900">No reports available</h3>
                            <p className="mt-1 text-sm text-gray-500">
                                {user.role === 'PATIENT'
                                    ? 'Your lab reports will appear here once uploaded.'
                                    : 'Start by uploading lab reports for your patients.'
                                }
                            </p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}

export default Reports