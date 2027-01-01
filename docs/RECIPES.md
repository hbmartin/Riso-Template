# Optional app features

Start from a user action and add only the components and permissions that action requires. These recipes are independent. Keep the base app usable offline.

## Add tabs or a second collection

Give each tab a stable key and save the selected key with the navigation state. For example, keep a Tasks editor and a Projects editor with their own stores and ViewModel keys. Put the tab control in the common header. Add a tab destination to the editor's navigation contract so leaving a dirty tab uses the same Save, Discard and Cancel behavior. Remember the pager and selection for each tab. Only the visible tab should register a hardware key listener. Test a failed save followed by a tab change, Back and rotation.

## Share an appearance across activities

Extract the settings collection, window colors and `RisoTheme` wrapper from `MainActivity` and `App` into a common host. Give each activity the same application-scoped preference store and collect with lifecycle awareness. Use one DataStore instance per file. Reuse the launch theme in the manifest. Test a cold launch into each activity, switching from Paper to Ink while both are in the task, and returning with Back.

## Read a small amount of data before unlock

A reminder app may need the next trigger time immediately after a restart. Keep the full collection and user text in ordinary credential-protected storage. Write only the minimum schedule information to a separate file using `createDeviceProtectedStorageContext()`. Declare just the necessary component as Direct Boot aware and handle locked boot if the feature needs it. Check unlock state before reading the ordinary store. After unlock, reconcile with the main collection and clear stale copies. Test a reboot with a screen lock, before and after the first unlock. [Android Direct Boot guide](https://developer.android.com/privacy-and-security/direct-boot)

## Open a saved record from a widget or notification

1. Define an explicit intent for `MainActivity` with a stable record ID. Give each action a distinct request code or data URI so taps for different records remain distinct. Use immutable pending intents for ordinary taps. [Pending intent guidance](https://developer.android.com/privacy-and-security/risks/pending-intent)
2. Parse the ID in the app's release entry point. Keep validation and record lookup in the normal navigation path described in [the development guide](DEVELOPMENT.md#open-the-app-from-a-widget-notification-or-other-app). Test a cold launch, an existing activity, a missing record and a dirty editor.
3. For a widget, register a provider with its metadata, render an empty state and refresh it when its data changes. Keep refreshes event-driven. [Widget guide](https://developer.android.com/develop/ui/views/appwidgets)
4. For a notification, create the channel, check whether notifications are allowed and attach the pending intent. When the app needs ordinary notifications on Android 13 or later, declare and request `POST_NOTIFICATIONS`. Give users an in-app way to find the same information if notifications are off. [Notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)

## Receive an event in the background

Choose a receiver scoped to the visible activity for temporary observation. For events that must work while the app is closed, check whether Android allows a manifest receiver for that action. Keep receivers private wherever possible, validate the action and extras, and schedule longer work outside `onReceive`. Make duplicate delivery safe. Record every required permission and exported component in `config/release-policy.json` and check the merged release manifest. Test with a missing or malformed extra and with a repeated event. [Broadcast guide](https://developer.android.com/develop/background-work/background-tasks/broadcasts)

## Introduce a permission on first use

Show what works without permission. For example, let someone create a reminder, then offer **Enable alerts** and **Later**. Explain why alerts need access before launching the system prompt. Use a permission request contract from the user's action and recheck the current grant on return. On denial, keep the reminder and explain which behavior is unavailable. Offer a deliberate retry or a link to system settings as appropriate. Save only onboarding progress. Record the permission and its reason in `config/release-policy.json` and check the merged release manifest. Recheck grants when the protected action is used, including after revocation. Test acceptance, deferral, denial, recreation and a later grant in system settings. [Runtime permission guide](https://developer.android.com/training/permissions/requesting)
