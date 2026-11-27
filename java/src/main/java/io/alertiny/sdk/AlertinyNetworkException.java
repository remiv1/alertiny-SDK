package io.alertiny.sdk;

public final class AlertinyNetworkException extends AlertinyException {
    public AlertinyNetworkException() {
        super("Alertiny request failed or returned invalid JSON");
    }
}