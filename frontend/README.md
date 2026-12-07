# Frontend

One Flutter app for iOS, Android, and the web. The API is the permission boundary. This app hides actions a role should not use, and the server still rejects a call that should not happen.

```bash
flutter pub get
flutter test
flutter run -d chrome --dart-define=API_BASE=http://127.0.0.1:8000
```

Screens: phone login, property list, property detail, appliance pictures and history, service request, company queue, job completion with charge lines, support-admin catalog, and `/a/:token` for an appliance sticker.

The Flutter SDK used to generate the platform projects is not committed. Install Flutter, then run the commands above from this directory.
