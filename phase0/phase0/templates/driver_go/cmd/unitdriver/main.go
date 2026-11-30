// Execution interface (agreement 4.2) for Go targets.
//
// Reads one request from stdin, {"unit_id": "CALC-FEE", "state": {"WS-AMOUNT": "123.45"}}, runs the unit
// and writes {"unit_id": ..., "status": "ok"|"error", "message": ..., "state": {...}} to stdout.
//
// Phase 1 fills units: one entry per translated unit, mapping the input state (field_id -> canonical value)
// to the output state. A unit reports a COBOL runtime failure by returning a non-nil error. No file I/O here:
// the verifier's T0 lint rejects files the COBOL program does not declare.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"sort"
)

type state = map[string]string

type unitFunc func(state) (state, error)

var units = map[string]unitFunc{
	// "CALC-FEE": func(s state) (state, error) { p := prog.FromState(s); p.CalcFee(); return p.ToState(), nil },
}

type request struct {
	UnitID string `json:"unit_id"`
	State  state  `json:"state"`
}

type response struct {
	UnitID  string  `json:"unit_id"`
	Status  string  `json:"status"`
	Message *string `json:"message"`
	State   state   `json:"state"`
}

func handle(req request) response {
	if req.State == nil {
		req.State = state{}
	}
	unit, ok := units[req.UnitID]
	if !ok {
		known := make([]string, 0, len(units))
		for k := range units {
			known = append(known, k)
		}
		sort.Strings(known)
		msg := fmt.Sprintf("unknown unit_id %s; known: %v", req.UnitID, known)
		return response{req.UnitID, "error", &msg, req.State}
	}
	in := state{}
	for k, v := range req.State {
		in[k] = v
	}
	out, err := unit(in)
	if err != nil {
		msg := err.Error()
		return response{req.UnitID, "error", &msg, req.State}
	}
	return response{req.UnitID, "ok", nil, out}
}

func main() {
	data, err := io.ReadAll(os.Stdin)
	if err != nil {
		fmt.Fprintln(os.Stderr, "unitdriver: reading stdin:", err)
		os.Exit(2)
	}
	var req request
	if err := json.Unmarshal(data, &req); err != nil {
		fmt.Fprintln(os.Stderr, "unitdriver: bad request:", err)
		os.Exit(2)
	}
	out, err := json.Marshal(handle(req))
	if err != nil {
		fmt.Fprintln(os.Stderr, "unitdriver: encoding response:", err)
		os.Exit(2)
	}
	fmt.Println(string(out))
}
