# R8 configuration for release builds.
#
# The template has no reflection-heavy dependencies, no native ABI requirements
# and no service loaders. Keep stack traces readable and let R8 remove the rest.
-keepattributes SourceFile,LineNumberTable