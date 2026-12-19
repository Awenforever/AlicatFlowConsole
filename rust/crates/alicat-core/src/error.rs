//! Shared error types for the core (no UI, no Python).

use std::fmt;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CoreError {
    Transport(String),
    PortBusy(String),
    PortNotFound(String),
    ReadOnlyViolation(String),
    Protocol(String),
    UnitMismatch(String),
    DeviceRejected(String),
    FrameNoise(String),
    Config(String),
}

impl CoreError {
    pub fn is_transport(&self) -> bool {
        matches!(self, CoreError::Transport(_) | CoreError::PortBusy(_) | CoreError::PortNotFound(_) | CoreError::ReadOnlyViolation(_))
    }
    pub fn is_protocol(&self) -> bool {
        matches!(self, CoreError::Protocol(_) | CoreError::UnitMismatch(_) | CoreError::DeviceRejected(_) | CoreError::FrameNoise(_))
    }
    pub fn message(&self) -> &str {
        match self {
            CoreError::Transport(m) | CoreError::PortBusy(m) | CoreError::PortNotFound(m)
            | CoreError::ReadOnlyViolation(m) | CoreError::Protocol(m) | CoreError::UnitMismatch(m)
            | CoreError::DeviceRejected(m) | CoreError::FrameNoise(m) | CoreError::Config(m) => m,
        }
    }
}

impl fmt::Display for CoreError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str(self.message()) }
}
impl std::error::Error for CoreError {}

pub type CoreResult<T> = Result<T, CoreError>;

pub fn transport<T>(message: impl Into<String>) -> CoreResult<T> { Err(CoreError::Transport(message.into())) }
