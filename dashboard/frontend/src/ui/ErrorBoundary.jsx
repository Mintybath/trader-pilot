// ui/ErrorBoundary.jsx -- per-page boundary: a render crash inside one page
// shows a glass error card while the shell (nav, other state) stays alive.

import { Component } from 'react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div className="glass" style={{ padding: 28, margin: 24, textAlign: 'center' }}>
          <div className="c-sell" style={{ fontWeight: 650 }}>This page hit a rendering error</div>
          <div className="dim" style={{ fontSize: 12, marginTop: 8 }}>{String(this.state.error)}</div>
          <button className="btn" style={{ marginTop: 16 }} onClick={() => this.setState({ error: null })}>
            Try again
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
