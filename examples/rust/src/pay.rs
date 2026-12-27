//! Importe exacto de un recaudo Pay. La entrada se expresa en pesos colombianos.
use std::process::ExitCode;

fn hundredths(raw: &str) -> Option<u64> {
    let (whole, fraction) = raw.split_once('.').unwrap_or((raw, "00"));
    if whole.is_empty()
        || !whole.bytes().all(|b| b.is_ascii_digit())
        || !fraction.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    let scale = match fraction.len() {
        1 => 10,
        2 => 1,
        _ => return None,
    };
    let minor = fraction.parse::<u64>().ok()? * scale;
    let amount = whole
        .parse::<u64>()
        .ok()?
        .checked_mul(100)?
        .checked_add(minor)?;
    (100_000..=1_210_000_000)
        .contains(&amount)
        .then_some(amount)
}

fn draft(raw: &str) -> Option<String> {
    let amount = hundredths(raw)?;
    let pesos = amount / 100;
    let value = match amount % 100 {
        0 => pesos.to_string(),
        fraction => format!("{pesos}.{fraction:02}"),
    };
    Some(format!(
        r#"{{"reference_code":"DEMO-P-17","amount":{value},"expiration":1200}}"#
    ))
}

pub(super) fn run(raw: Option<&str>) -> ExitCode {
    let Some(body) = raw.and_then(draft) else {
        eprintln!("Indica pesos entre 1000 y 12100000 con máximo dos decimales");
        return ExitCode::FAILURE;
    };
    println!("{body}");
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bounds_and_fractional_values_are_exact() {
        assert_eq!(hundredths("1000"), Some(100_000));
        assert_eq!(hundredths("12100000.00"), Some(1_210_000_000));
        assert_eq!(hundredths("1500.1"), Some(150_010));
        assert_eq!(hundredths("1500.01"), Some(150_001));
    }

    #[test]
    fn malformed_out_of_bounds_and_overflow_are_rejected() {
        for value in [
            "999.99",
            "12100000.01",
            "1000.123",
            "1e3",
            "1000,1",
            "1000.",
            "+1000",
            "-1000",
            " 1000",
            "NaN",
            "",
            "1000.1.2",
            "18446744073709551615",
            "18446744073709551616",
        ] {
            assert_eq!(draft(value), None, "{value}");
        }
    }

    #[test]
    fn preserves_fractional_pesos_in_local_drafts() {
        for (input, expected) in [("1500.1", "1500.10"), ("1500.01", "1500.01")] {
            let field = format!(r#""amount":{expected},"expiration":1200"#);
            assert!(draft(input).is_some_and(|body| body.contains(&field)));
        }
    }

    #[test]
    fn matches_the_http_example() {
        let doc = include_str!("../../../skills/factus-pay/SKILL.md");
        let expected = doc.lines().find(|line| line.starts_with('{'));
        assert!(expected.is_some());
        assert_eq!(draft("19040").as_deref(), expected);
        assert_eq!(draft("19040.00").as_deref(), expected);
    }
}
