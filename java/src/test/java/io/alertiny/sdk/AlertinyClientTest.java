package io.alertiny.sdk;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

class AlertinyClientTest {
    @Test
    void operationsTransmitExpectedRequests() throws Exception {
        List<HttpRequest> requests = new ArrayList<>();
        AlertinyClient client = new AlertinyClient("https://example.com/prefix", "secret-token", Duration.ofSeconds(4),
                request -> { requests.add(request); return new AlertinyClient.WireResponse(200, "{\"status\":\"pending\"}"); });
        assertEquals("pending", client.createMail(new ObjectMapper().readTree("{\"sender\":\"a@example.com\"}")).get("status").asText());
        client.listMails();
        client.getMail("a/b");
        client.retryMail("a/b");
        client.processMail("a/b");
        client.sendMail(new ObjectMapper().readTree("{\"sender\":\"a@example.com\"}"));
        client.getConfig();
        client.listTemplates();
        client.getTemplate("a/b");
        client.getHealth();
        assertEquals(List.of("POST", "GET", "GET", "POST", "PUT", "POST", "GET", "GET", "GET", "GET"),
            requests.stream().map(HttpRequest::method).toList());
        assertEquals(List.of("/prefix/api/v1/mails/", "/prefix/api/v1/mails/", "/prefix/api/v1/mails/a%2Fb",
            "/prefix/api/v1/mails/a%2Fb/retry", "/prefix/api/v1/mails/send/a%2Fb",
            "/prefix/api/v1/mails/send", "/prefix/api/v1/config", "/prefix/api/v1/config/templates",
            "/prefix/api/v1/config/templates/a%2Fb", "/prefix/health"),
                requests.stream().map(request -> request.uri().getRawPath()).toList());
        for (HttpRequest request : requests.subList(0, 9)) {
            assertEquals("Bearer secret-token", request.headers().firstValue("Authorization").orElseThrow());
            assertEquals(Duration.ofSeconds(4), request.timeout().orElseThrow());
        }
        assertTrue(requests.get(9).headers().firstValue("Authorization").isEmpty());
        assertEquals("application/json", requests.get(0).headers().firstValue("Content-Type").orElseThrow());
    }

    @Test
    void templatesPreserveJsonArray() {
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(1),
                request -> new AlertinyClient.WireResponse(200, "[{\"name\":\"service_down\"}]"));
        assertTrue(client.listTemplates().isArray());
        assertEquals("service_down", client.listTemplates().get(0).get("name").asText());
    }

    @Test
    void draftAndDirectSendPreserveResponses() throws Exception {
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(1),
                request -> request.uri().getPath().endsWith("/send")
                        ? new AlertinyClient.WireResponse(202, "{\"id\":\"2\",\"status\":\"pending\"}")
                        : new AlertinyClient.WireResponse(202,
                        "{\"id\":\"1\",\"status\":\"draft\",\"subject\":\"Sujet\",\"html\":\"<p>Corps</p>\"}"));
        var payload = new ObjectMapper().readTree("{}");
        var draft = client.createMail(payload);
        assertEquals("draft", draft.get("status").asText());
        assertEquals("Sujet", draft.get("subject").asText());
        assertEquals("<p>Corps</p>", draft.get("html").asText());
        assertEquals("pending", client.sendMail(payload).get("status").asText());
    }

        @Test
        void typedMailRequestPreservesJsonContractAndRawCalls() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        MailRequest payload = new MailRequest("alerts@example.com", "service_down",
            List.of(new MailRequest.JinjaValue("service", "API")),
            List.of(new MailRequest.Recipient("ops@example.com")), "Sujet", List.of("invalid"));
        assertEquals(mapper.readTree("""
            {"sender":"alerts@example.com","template":"service_down","subject":"Sujet",
             "jinja_values":[{"key":"service","value":"API"}],
             "recipient":[{"email":"ops@example.com"}],"attachments":["invalid"]}
            """), mapper.valueToTree(payload));
        MailRequest defaults = new MailRequest("a@example.com", "template", List.of(), List.of());
        assertNull(defaults.subject());
        assertEquals(List.of(), defaults.attachments());
        List<HttpRequest> requests = new ArrayList<>();
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(1),
            request -> { requests.add(request); return new AlertinyClient.WireResponse(202, "{}"); });
        client.createMail(payload);
        client.sendMail(payload);
        client.createMail(mapper.readTree("{}"));
        client.createMail(null);
        assertEquals(4, requests.size());
        assertTrue(requests.get(3).headers().firstValue("Content-Type").isEmpty());
        assertThrows(IllegalArgumentException.class, () -> client.createMail(42));
        }

        @Test
        @EnabledIfEnvironmentVariable(named = "ALERTINY_TEST_BASE_URL", matches = ".+")
        void completeWorkflowAgainstIsolatedLocalApi() throws Exception {
        AlertinyClient client = new AlertinyClient(
            System.getenv("ALERTINY_TEST_BASE_URL"), System.getenv("ALERTINY_TEST_TOKEN"));
        assertEquals("OK", client.getHealth().get("API").asText());
        assertEquals("smtp.example.com", client.getConfig().get("smtp").get("server").asText());
        assertTrue(client.listTemplates().isArray());
        assertEquals("service_down", client.getTemplate("service_down").get("name").asText());
        var payload = new MailRequest("alerts@example.com", "service_down.html",
            List.of(new MailRequest.JinjaValue("service", "API"), new MailRequest.JinjaValue("hostname", "host-01")),
            List.of(new MailRequest.Recipient("ops@example.com")));
        var draft = client.createMail(payload);
        assertEquals("draft", draft.get("status").asText());
        assertEquals("Service API indisponible", draft.get("subject").asText());
        assertTrue(draft.get("html").asText().contains("API"));
        String mailId = draft.get("id").asText();
        assertEquals("sent", client.processMail(mailId).get("status").asText());
        assertEquals("sent", client.processMail(mailId).get("status").asText());
        assertEquals(3955, client.getMail(mailId).get("imap_uid").asInt());
        assertTrue(client.listMails().get("mails").isArray());
        assertEquals("pending", client.sendMail(payload).get("status").asText());
        var invalid = new MailRequest(payload.sender(), payload.template(), payload.jinjaValues(),
            payload.recipient(), null, List.of("invalid"));
        assertEquals(422, assertThrows(AlertinyHttpException.class, () -> client.createMail(invalid)).getStatus());
        assertEquals(404, assertThrows(AlertinyHttpException.class,
            () -> client.getTemplate("absent")).getStatus());
        }

    @Test
    void errorsPreserveRedactedStructuredDetail() {
        for (int status : List.of(301, 401, 404, 409, 422, 500, 503)) {
            AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(1),
                    request -> new AlertinyClient.WireResponse(status, "{\"detail\":[{\"msg\":\"secret-token invalid\"}]}"));
            AlertinyHttpException error = assertThrows(AlertinyHttpException.class, client::listMails);
            assertEquals(status, error.getStatus());
            assertEquals("[REDACTED] invalid", error.getDetail().get(0).get("msg").asText());
            assertFalse(error.getMessage().contains("secret-token"));
        }
    }

    @Test
    void networkFailureDoesNotLeakTokenOrRetry() {
        int[] calls = {0};
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofMillis(1),
                request -> { calls[0]++; throw new HttpTimeoutException("secret-token"); });
        AlertinyNetworkException error = assertThrows(AlertinyNetworkException.class, client::listMails);
        assertFalse(error.getMessage().contains("secret-token"));
        assertEquals(1, calls[0]);
    }

    @Test
    void redirectsAreDisabledAndConnectionTimeoutIsConfigured() {
        HttpClient client = AlertinyClient.createHttpClient(Duration.ofSeconds(4));
        assertEquals(HttpClient.Redirect.NEVER, client.followRedirects());
        assertEquals(Duration.ofSeconds(4), client.connectTimeout().orElseThrow());
    }

        @Test
        void networkFailureAndInvalidConfigurationAreRejected() {
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(1),
            request -> { throw new IOException("secret-token"); });
        AlertinyNetworkException error = assertThrows(AlertinyNetworkException.class, client::listMails);
        assertFalse(error.getMessage().contains("secret-token"));
        assertThrows(IllegalArgumentException.class,
            () -> new AlertinyClient("https://user:password@example.com", "token"));
        assertThrows(IllegalArgumentException.class,
            () -> new AlertinyClient("https://example.com", "bad\ntoken"));
        assertThrows(IllegalArgumentException.class,
            () -> new AlertinyClient("https://example.com", "token", Duration.ZERO));
        }
}