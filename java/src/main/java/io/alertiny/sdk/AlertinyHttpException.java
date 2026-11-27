package io.alertiny.sdk;

import com.fasterxml.jackson.databind.JsonNode;

public final class AlertinyHttpException extends AlertinyException {
    private final int status;
    private final JsonNode detail;

    public AlertinyHttpException(int status, JsonNode detail) {
        super("Alertiny HTTP " + status);
        this.status = status;
        this.detail = detail;
    }

    public int getStatus() { return status; }
    public JsonNode getDetail() { return detail; }
}