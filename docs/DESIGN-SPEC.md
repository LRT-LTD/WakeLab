# Design specification

WakeLab preserves a lightweight, dark, responsive operations interface. The original Wake-on-LAN workflow remains embedded in the shell. Tools provides System, Summary, Services, Network, WOL Candidates, and API views using read-only endpoints.

The UI must remain usable without an inventory, escape inserted API content, avoid external visual dependencies, and clearly distinguish live observations from capabilities. Configuration and runtime state remain outside committed source.
