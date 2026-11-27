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

class AlertinyClientTest {
    @Test
    void operationsTransmitExpectedRequests() throws Exception {
        List<HttpRequest> requests = new ArrayList<>();
        AlertinyClient client = new AlertinyClient("https://example.com", "secret-token", Duration.ofSeconds(4),
                request -> { requests.add(request); return new AlertinyClient.WireResponse(200, "{\"status\":\"pending\"}"); });
        assertEquals("pending", client.createMail(new ObjectMapper().readTree("{\"sender\":\"a@example.com\"}")).get("status").asText());
        client.listMails();
        client.getMail("a/b");
        client.retryMail("a/b");
        client.processMail("a/b");
        assertEquals(List.of("POST", "GET", "GET", "POST", "PUT"), requests.stream().map(HttpRequest::method).toList());
        assertEquals(List.of("/api/v1/mails/", "/api/v1/mails/", "/api/v1/mails/a%2Fb",
                "/api/v1/mails/a%2Fb/retry", "/api/v1/mails/send/a%2Fb"),
                requests.stream().map(request -> request.uri().getRawPath()).toList());
        for (HttpRequest request : requests) {
            assertEquals("Bearer secret-token", request.headers().firstValue("Authorization").orElseThrow());
            assertEquals(Duration.ofSeconds(4), request.timeout().orElseThrow());
        }
        assertEquals("application/json", requests.get(0).headers().firstValue("Content-Type").orElseThrow());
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