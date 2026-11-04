import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/api_client.dart';

class AsyncValueView<T> extends StatelessWidget {
  const AsyncValueView({
    super.key,
    required this.value,
    required this.data,
    this.onRetry,
    this.errorAction,
    this.loading,
    this.keepPreviousOnReload = false,
  });

  final AsyncValue<T> value;
  final Widget Function(T data) data;
  final VoidCallback? onRetry;
  final Widget? errorAction;
  final Widget? loading;
  final bool keepPreviousOnReload;

  @override
  Widget build(BuildContext context) => value.when(
    skipLoadingOnReload: keepPreviousOnReload,
    data: data,
    error: (error, _) => ErrorMessage(error: error, onRetry: onRetry, action: errorAction),
    loading: () => loading ?? const Center(child: CircularProgressIndicator()),
  );
}

class ErrorMessage extends StatelessWidget {
  const ErrorMessage({super.key, required this.error, this.onRetry, this.action});

  final Object error;
  final VoidCallback? onRetry;
  final Widget? action;

  String get _message => error is ApiException
      ? (error as ApiException).message
      : 'Something went wrong. Please try again.';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final button =
        action ??
        (onRetry == null
            ? null
            : FilledButton.tonal(onPressed: onRetry, child: const Text('Try again')));
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.cloud_off_outlined, size: 40, color: theme.colorScheme.error),
            const SizedBox(height: 12),
            Text(_message, textAlign: TextAlign.center, style: theme.textTheme.bodyLarge),
            if (button != null) ...[const SizedBox(height: 16), button],
          ],
        ),
      ),
    );
  }
}
