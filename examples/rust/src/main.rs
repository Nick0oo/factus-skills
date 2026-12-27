//! Simulación exclusivamente local. No se conecta a Factus ni toma credenciales.
use std::process::ExitCode;
mod pay;

const BODY: &str = include_str!("../../../skills/factus-ventas/references/venta.json");
const REFERENCE: &str = "DEMO-V-17";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Lookup {
    MatchingValidated,
    Absent,
    Uncertain,
    Conflict,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Response {
    Validated,
    Timeout,
    Pending,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Outcome {
    Draft,
    Confirmed,
    Investigate,
}

trait Gateway {
    fn validate(&mut self, body: &str) -> Response;
    fn lookup(&mut self, reference: &str) -> Lookup;
}

fn issue(gateway: &mut impl Gateway, approved: bool, retry_approved: bool) -> Outcome {
    if !approved {
        return Outcome::Draft;
    }
    match gateway.validate(BODY) {
        Response::Validated => Outcome::Confirmed,
        Response::Pending => Outcome::Investigate,
        Response::Timeout => match gateway.lookup(REFERENCE) {
            Lookup::MatchingValidated => Outcome::Confirmed,
            Lookup::Absent if retry_approved && gateway.validate(BODY) == Response::Validated => {
                Outcome::Confirmed
            }
            _ => Outcome::Investigate,
        },
    }
}

struct Demo {
    lookup: Lookup,
    second_response: Response,
    attempts: usize,
}

impl Gateway for Demo {
    fn validate(&mut self, body: &str) -> Response {
        self.attempts += 1;
        println!(
            "POST /v2/bills/validate · intento {} · {} bytes",
            self.attempts,
            body.len()
        );
        if self.attempts == 1 {
            Response::Timeout
        } else {
            self.second_response
        }
    }

    fn lookup(&mut self, reference: &str) -> Lookup {
        println!("GET /v2/bills?filter%5Breference_code%5D={reference}");
        self.lookup
    }
}

fn main() -> ExitCode {
    let scenario = std::env::args().nth(1).unwrap_or_default();
    let (lookup, second_response) = match scenario.as_str() {
        "pay" => return pay::run(std::env::args().nth(2).as_deref()),
        "" | "borrador" | "ausente" => (Lookup::Absent, Response::Validated),
        "existente" => (Lookup::MatchingValidated, Response::Validated),
        "diferente" => (Lookup::Conflict, Response::Pending),
        "incierta" => (Lookup::Uncertain, Response::Pending),
        "pendiente" => (Lookup::Absent, Response::Pending),
        "timeout" => (Lookup::Absent, Response::Timeout),
        _ => {
            eprintln!("Usa borrador, ausente, existente, diferente, incierta, pendiente o timeout");
            return ExitCode::FAILURE;
        }
    };
    let mut gateway = Demo {
        lookup,
        second_response,
        attempts: 0,
    };
    let simulated_approval = !scenario.is_empty() && scenario != "borrador";
    println!("Simulación sin red · {REFERENCE}");
    match issue(&mut gateway, simulated_approval, simulated_approval) {
        Outcome::Draft => println!("Borrador sin emitir"),
        Outcome::Confirmed => println!("Resultado simulado validado"),
        Outcome::Investigate => println!("Detener y conciliar manualmente"),
    }
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Recorder {
        lookup: Lookup,
        responses: std::collections::VecDeque<Response>,
        requests: Vec<String>,
    }

    impl Gateway for Recorder {
        fn validate(&mut self, body: &str) -> Response {
            self.requests.push(body.to_string());
            self.responses.pop_front().unwrap_or(Response::Pending)
        }

        fn lookup(&mut self, reference: &str) -> Lookup {
            self.requests.push(reference.to_string());
            self.lookup
        }
    }

    fn simulation(lookup: Lookup, second: Response) -> Recorder {
        Recorder {
            lookup,
            responses: [Response::Timeout, second].into(),
            requests: vec![],
        }
    }

    #[test]
    fn approval_precedes_any_request() {
        let mut gateway = simulation(Lookup::Absent, Response::Validated);
        assert_eq!(issue(&mut gateway, false, true), Outcome::Draft);
        assert_eq!(gateway.requests, Vec::<String>::new());
    }

    #[test]
    fn retries_identical_body_only_after_lookup() {
        let mut gateway = simulation(Lookup::Absent, Response::Validated);
        assert_eq!(issue(&mut gateway, true, true), Outcome::Confirmed);
        assert!(BODY.contains(&format!(r#""reference_code": "{REFERENCE}""#)));
        assert_eq!(gateway.requests, [BODY, REFERENCE, BODY]);
    }

    #[test]
    fn no_third_attempt() {
        for second in [Response::Timeout, Response::Pending] {
            let mut gateway = simulation(Lookup::Absent, second);
            assert_eq!(issue(&mut gateway, true, true), Outcome::Investigate);
            assert_eq!(gateway.requests, [BODY, REFERENCE, BODY]);
        }
    }

    #[test]
    fn no_blind_resubmission() {
        for (lookup, retry, result) in [
            (Lookup::MatchingValidated, true, Outcome::Confirmed),
            (Lookup::Uncertain, true, Outcome::Investigate),
            (Lookup::Conflict, true, Outcome::Investigate),
            (Lookup::Absent, false, Outcome::Investigate),
        ] {
            let mut gateway = simulation(lookup, Response::Validated);
            assert_eq!(issue(&mut gateway, true, retry), result);
            assert_eq!(gateway.requests, [BODY, REFERENCE]);
        }
    }

    #[test]
    fn known_state_ends_without_lookup() {
        for (first, outcome) in [
            (Response::Validated, Outcome::Confirmed),
            (Response::Pending, Outcome::Investigate),
        ] {
            let mut gateway = Recorder {
                lookup: Lookup::Absent,
                responses: [first].into(),
                requests: vec![],
            };
            assert_eq!(issue(&mut gateway, true, true), outcome);
            assert_eq!(gateway.requests, [BODY]);
        }
    }
}
