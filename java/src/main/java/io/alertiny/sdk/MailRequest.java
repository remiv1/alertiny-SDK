package io.alertiny.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record MailRequest(
        String sender,
        String template,
        @JsonProperty("jinja_values") List<JinjaValue> jinjaValues,
        List<Recipient> recipient,
        String subject,
        List<String> attachments) {

    public MailRequest(String sender, String template, List<JinjaValue> jinjaValues, List<Recipient> recipient) {
        this(sender, template, jinjaValues, recipient, null, List.of());
    }

    public record Recipient(String email) { }

    public record JinjaValue(String key, String value) { }
}