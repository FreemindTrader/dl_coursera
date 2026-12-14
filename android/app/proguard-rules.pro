# Keep kotlinx-serialization generated serializers.
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** { *** Companion; }
-keepclasseswithmembers class kotlinx.serialization.json.** { kotlinx.serialization.KSerializer serializer(...); }
-keep,includedescriptorclasses class com.freemind.courseraoffline.**$$serializer { *; }
-keepclassmembers class com.freemind.courseraoffline.** { *** Companion; }
-keepclasseswithmembers class com.freemind.courseraoffline.** { kotlinx.serialization.KSerializer serializer(...); }
