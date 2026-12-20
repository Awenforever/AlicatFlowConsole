//! Raw device-register helpers used by the loopback control port (port of the window methods
//! read_device_register / write_device_register_same / write_device_register in main_window.py).
//! The commands are plain Alicat text commands ($$R / $$W); parsing here only extracts the
//! number a register read-back carries.

/// The last numeric token of a register read-back. Mirrors the Python parsing: replace '=' by
/// spaces, split on whitespace, keep the last token whose optional sign is followed by digits.
pub fn parse_register_number(line: &str) -> Option<String> {
    let replaced = line.replace('=', " ");
    let mut found: Option<String> = None;
    for token in replaced.split_whitespace() {
        let stripped = token.trim_start_matches(['+', '-']);
        if !stripped.is_empty() && stripped.chars().all(|c| c.is_ascii_digit()) {
            found = Some(token.to_string());
        }
    }
    found
}

/// The current register value as a plain non-negative integer (Python strips the sign).
pub fn register_current(digits: &str) -> Option<i64> {
    digits.trim_start_matches(['+', '-']).parse::<i64>().ok()
}

/// Outcome of writing a register back with the value it already holds (one EEPROM cycle).
#[derive(Clone, Debug, PartialEq)]
pub struct RegisterSameResult {
    pub register: i64,
    /// The value text written back (the digits as read).
    pub value: String,
    pub command: String,
    pub before: String,
    pub after: String,
}
impl RegisterSameResult {
    /// JSON fields of the control-port reply (without "ok").
    pub fn fields(&self) -> serde_json::Value {
        serde_json::json!({ "register": self.register, "value": self.value, "command": self.command, "before": self.before, "after": self.after })
    }
}

/// Outcome of a guarded register write (only if the register still holds expect_current).
#[derive(Clone, Debug, PartialEq)]
pub struct RegisterWriteResult {
    pub register: i64,
    pub current: i64,
    pub target: i64,
    pub command: String,
    pub reply: String,
    pub after: String,
}
impl RegisterWriteResult {
    pub fn fields(&self) -> serde_json::Value {
        serde_json::json!({ "register": self.register, "current": self.current, "target": self.target, "command": self.command, "reply": self.reply, "after": self.after })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn numeric_token_is_the_last_number_after_splitting_on_equals_and_spaces() {
        assert_eq!(parse_register_number("A $$R1=000065"), Some("000065".into()));
        assert_eq!(parse_register_number("A 1 65"), Some("65".into()), "the last numeric token wins");
        assert_eq!(parse_register_number("A $$R12 = -3"), Some("-3".into()));
        assert_eq!(parse_register_number("A $$R12=+0042 abc"), Some("+0042".into()));
        assert_eq!(parse_register_number("A $$R1=no digits here"), None);
        assert_eq!(parse_register_number(""), None);
        assert_eq!(parse_register_number("A $$R1=12.5"), None, "a decimal is not an integer token");
    }

    #[test]
    fn current_value_drops_the_sign_like_python() {
        assert_eq!(register_current("000065"), Some(65));
        assert_eq!(register_current("+0042"), Some(42));
        assert_eq!(register_current("-3"), Some(3));
        assert_eq!(register_current("abc"), None);
    }

    #[test]
    fn result_fields_carry_every_control_port_key() {
        let same = RegisterSameResult { register: 7, value: "12".into(), command: "A $$W7=12".into(), before: "A $$R7=12".into(), after: "A $$W7=12 OK".into() };
        let v = same.fields();
        for key in ["register", "value", "command", "before", "after"] { assert!(v.get(key).is_some(), "missing {key}"); }
        assert_eq!(v["value"], "12");
        let w = RegisterWriteResult { register: 7, current: 12, target: 13, command: "A $$W7=13".into(), reply: "A $$W7=13 OK".into(), after: "A $$R7=13".into() };
        let v = w.fields();
        for key in ["register", "current", "target", "command", "reply", "after"] { assert!(v.get(key).is_some(), "missing {key}"); }
        assert_eq!((v["current"].as_i64(), v["target"].as_i64()), (Some(12), Some(13)));
    }
}
