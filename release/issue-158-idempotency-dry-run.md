# Release publication idempotency dry run

This branch intentionally uses package version 1.0.0 while its commit differs from the already-published v1.0.0 tag target. The Verified Release workflow must complete its validation/build gates, resolve the remote tag, and fail closed at publication because the existing tag points to another commit.

This is a negative safety test only. It must not upload/clobber assets, create a second release, or move either v1.0.0 or v1.0.0-rc.1.
