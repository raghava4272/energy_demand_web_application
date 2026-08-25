import React, { Component } from 'react'


export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error) {
    console.error('[ErrorBoundary]', error)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="p-6 text-center">
          <p className="text-red-600 font-semibold text-sm mb-2">Something went wrong</p>
          <p className="text-xs text-slate-500 break-all">{this.state.error.message}</p>
          <button
            onClick={() => this.setState({ error: null })}
            className="mt-3 text-xs text-blue-600 underline"
          >
            Try again
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
