package io.alertiny.sdk;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.fasterxml.jackson.databind.node.TextNode;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class AlertinyClient {
    @SuppressWarnings("java:S1075")
    private static final String MAILS_PATH = "/api/v1/mails/";
    private final String baseUrl;
    private final String token;
    private final Duration timeout;
    private final Transport transport;
    private final ObjectMapper mapper = new ObjectMapper();

    record WireResponse(int status, String body) { }

    @FunctionalInterface
    interface Transport {
        WireResponse send(HttpRequest request) throws IOException, InterruptedException;
    }

    public AlertinyClient(String baseUrl, String token) {
        this(baseUrl, token, Duration.ofSeconds(30));
    }

    public AlertinyClient(String baseUrl, String token, Duration timeout) {
        this(baseUrl, token, timeout, createTransport(timeout));
    }

    AlertinyClient(String baseUrl, String token, Duration timeout, Transport transport) {
        URI uri = URI.create(Objects.requireNonNull(baseUrl));
        if (!("http".equalsIgnoreCase(uri.getScheme()) || "https".equalsIgnoreCase(uri.getScheme()))
                || uri.getHost() == null || uri.getUserInfo() != null
                || uri.getQuery() != null || uri.getFragment() != null) {
            throw new IllegalArgumentException("Invalid Alertiny base URL");
        }
        if (token == null || token.isEmpty() || token.contains("\r") || token.contains("\n")) {
            throw new IllegalArgumentException("Invalid Bearer token");
        }
        if (timeout == null || timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("Timeout must be positive");
        }
        String normalizedBase = baseUrl;
        while (normalizedBase.endsWith("/")) normalizedBase = normalizedBase.substring(0, normalizedBase.length() - 1);
        this.baseUrl = normalizedBase;
        this.token = token;
        this.timeout = timeout;
        this.transport = Objects.requireNonNull(transport);
    }

    private static Transport createTransport(Duration timeout) {
        HttpClient client = createHttpClient(timeout);
        return request -> {
            HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
            return new WireResponse(response.statusCode(), response.body());
        };
    }

    static HttpClient createHttpClient(Duration timeout) {
        return HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER).connectTimeout(timeout).build();
    }

    private JsonNode request(String method, String path, JsonNode payload) {
        return request(method, path, payload, true);
    }

    private JsonNode request(String method, String path, JsonNode payload, boolean authenticated) {
        try {
            HttpRequest.BodyPublisher body = payload == null ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(payload));
                HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(baseUrl + path))
                    .timeout(timeout)
                    .header("Accept", "application/json").method(method, body);
                if (authenticated) builder.header("Authorization", "Bearer " + token);
            if (payload != null) builder.header("Content-Type", "application/json");
            WireResponse response = transport.send(builder.build());
            return parseResponse(response);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AlertinyNetworkException();
        } catch (IOException error) {
            throw new AlertinyNetworkException();
        }
    }

    private JsonNode parseResponse(WireResponse response) {
        JsonNode result;
        try {
            result = mapper.readTree(response.body());
        } catch (IOException error) {
            if (response.status() >= 200 && response.status() < 300) {
                throw new AlertinyNetworkException();
            }
            result = null;
        }
        if (response.status() < 200 || response.status() >= 300) {
            JsonNode detail = result != null && result.isObject() && result.has("detail")
                    ? result.get("detail") : result;
            throw new AlertinyHttpException(response.status(), redact(detail));
        }
        if (result == null) throw new AlertinyNetworkException();
        return result;
    }

    private JsonNode redact(JsonNode value) {
        if (value == null) return null;
        if (value.isTextual()) return TextNode.valueOf(value.asText().replace(token, "[REDACTED]"));
        if (value.isArray()) {
            ArrayNode result = mapper.createArrayNode();
            value.forEach(item -> result.add(redact(item)));
            return result;
        }
        if (value.isObject()) {
            ObjectNode result = mapper.createObjectNode();
            value.fields().forEachRemaining(entry -> result.set(
                    entry.getKey().replace(token, "[REDACTED]"), redact(entry.getValue())));
            return result;
        }
        return value;
    }

    private static String encode(String mailId) {
        return URLEncoder.encode(mailId, StandardCharsets.UTF_8).replace("+", "%20");
    }

    public JsonNode createMail(JsonNode payload) { return request("POST", MAILS_PATH, payload); }
    public JsonNode createMail(Object payload) { return createMail(mailRequest(payload)); }
    public JsonNode sendMail(JsonNode payload) { return request("POST", MAILS_PATH + "send", payload); }
    public JsonNode sendMail(Object payload) { return sendMail(mailRequest(payload)); }
    public JsonNode listMails() { return request("GET", MAILS_PATH, null); }
    public JsonNode getMail(String mailId) { return request("GET", MAILS_PATH + encode(mailId), null); }
    public JsonNode retryMail(String mailId) { return request("POST", MAILS_PATH + encode(mailId) + "/retry", null); }
    public JsonNode processMail(String mailId) { return request("PUT", MAILS_PATH + "send/" + encode(mailId), null); }
    public JsonNode getConfig() { return request("GET", "/api/v1/config", null); }
    public JsonNode listTemplates() { return request("GET", "/api/v1/config/templates", null); }
    public JsonNode getTemplate(String name) { return request("GET", "/api/v1/config/templates/" + encode(name), null); }
    public JsonNode getHealth() { return request("GET", "/health", null, false); }

    private JsonNode mailRequest(Object payload) {
        if (!(payload instanceof MailRequest)) {
            throw new IllegalArgumentException("Expected a MailRequest");
        }
        return mapper.valueToTree(payload);
    }
}