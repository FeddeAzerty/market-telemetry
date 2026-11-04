typedef Json = Map<String, Object?>;

double readDouble(Object? value) => (value! as num).toDouble();

double? readDoubleOrNull(Object? value) => value == null ? null : (value as num).toDouble();

DateTime readTime(Object? value) => DateTime.parse(value! as String);

DateTime? readTimeOrNull(Object? value) => value == null ? null : DateTime.parse(value as String);

List<T> readList<T>(Object? value, T Function(Json json) fromJson) =>
    (value! as List<Object?>).map((item) => fromJson(item! as Json)).toList();
