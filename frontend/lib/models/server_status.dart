import 'json.dart';

class ServerStatus {
  const ServerStatus({required this.demoData});

  factory ServerStatus.fromJson(Json json) =>
      ServerStatus(demoData: json['demo_data'] as bool? ?? false);

  final bool demoData;
}
