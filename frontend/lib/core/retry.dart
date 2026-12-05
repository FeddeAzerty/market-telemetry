import 'api_client.dart';

const maxRetries = 3;

Duration? apiRetry(int retryCount, Object error) {
  if (retryCount >= maxRetries) return null;
  if (error is! Exception) return null;
  if (error is ApiException && error.isClientError) return null;
  return Duration(milliseconds: 500 * (1 << retryCount));
}

Duration? wakeRetry(int retryCount, Object error) {
  if (error is ApiException && error.timedOut) return null;
  return apiRetry(retryCount, error);
}
