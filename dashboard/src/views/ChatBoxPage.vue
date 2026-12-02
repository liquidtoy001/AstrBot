<script setup>
import Chat from '@/components/chat/Chat.vue'
import { useCustomizerStore } from '@/stores/customizer';
const customizer = useCustomizerStore();
</script>

<template>
    <!-- BlankLayout already provides the v-app. A second one nests the layout,
         which puts the chat sidebar over the conversation. -->
    <v-theme-provider :theme="customizer.uiTheme" with-background>
        <v-main>
            <div id="container">
                <Chat :chatbox-mode="true"></Chat>
            </div>
        </v-main>
    </v-theme-provider>
</template>

<style scoped>
#container {
    width: 100%;
    height: 100vh;
}
</style>